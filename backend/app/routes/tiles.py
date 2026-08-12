"""Map tile proxy. The frontend loads all basemap tiles through here.

Why a proxy instead of direct tile URLs:
  - one place to swap or key a provider without touching the frontend
  - server-side caching, so repeated views cost the upstream nothing
  - no CORS or referrer issues in any embedding context
  - graceful degradation: if the upstream is unreachable, a generated
    fallback tile renders so the map is never a blank void

Providers are free services: Esri World Imagery (satellite), OpenStreetMap
(streets), Carto (dark), Esri World Topo (terrain). Attribution is rendered
by the frontend. For OSM at production scale, respect the tile usage policy
or point the streets provider at a commercial mirror.
"""
import hashlib
import io
import logging
from collections import OrderedDict

import httpx
from fastapi import APIRouter, HTTPException, Response

log = logging.getLogger("dealflow.tiles")

router = APIRouter(prefix="/api/tiles", tags=["tiles"])

PROVIDERS: dict[str, str] = {
    "satellite": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    "streets": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    "dark": "https://basemaps.cartocdn.com/dark_all/{z}/{x}/{y}.png",
    "terrain": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
}

# In-process LRU tile cache. ~2000 tiles at ~30KB apiece stays near 60MB.
_cache: OrderedDict[str, bytes] = OrderedDict()
_CACHE_MAX = 2000

_client: httpx.Client | None = None


def _http() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(
            timeout=8,
            headers={"User-Agent": "DealFlow/1.0 (real estate operating system)"},
            follow_redirects=True,
        )
    return _client


def _fallback_tile(provider: str, z: int, x: int, y: int) -> bytes:
    """A generated tile so the map renders even with no upstream reach:
    terrain-toned ground with a faint graticule and a light watermark."""
    from PIL import Image, ImageDraw

    dark = provider == "dark"
    ground = (18, 24, 21) if dark else (228, 233, 229)
    line = (34, 45, 39) if dark else (207, 217, 212)
    rng = int(hashlib.sha256(f"{z}/{x}/{y}".encode()).hexdigest()[:8], 16)
    img = Image.new("RGB", (256, 256), ground)
    draw = ImageDraw.Draw(img)
    # Subtle variation so adjacent tiles do not band.
    for i in range(6):
        seed = (rng >> (i * 4)) & 0xFF
        cx, cy, r = (seed * 97) % 256, (seed * 61) % 256, 40 + (seed % 60)
        shade = (24, 33, 28) if dark else (219, 226, 221)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=shade)
    draw.line([(0, 0), (0, 256)], fill=line)
    draw.line([(0, 0), (256, 0)], fill=line)
    if (x + y) % 4 == 0:
        draw.text((10, 120), "offline basemap", fill=line)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


@router.get("/{provider}/{z}/{x}/{y}.png")
def tile(provider: str, z: int, x: int, y: int):
    if provider not in PROVIDERS:
        raise HTTPException(404, "Unknown tile provider")
    if not (0 <= z <= 20):
        raise HTTPException(422, "Zoom out of range")
    key = f"{provider}/{z}/{x}/{y}"
    if key in _cache:
        _cache.move_to_end(key)
        return Response(_cache[key], media_type="image/png",
                        headers={"Cache-Control": "public, max-age=86400"})
    url = PROVIDERS[provider].format(z=z, x=x, y=y)
    try:
        resp = _http().get(url)
        resp.raise_for_status()
        data = resp.content
        _cache[key] = data
        if len(_cache) > _CACHE_MAX:
            _cache.popitem(last=False)
        return Response(data, media_type=resp.headers.get("content-type", "image/png"),
                        headers={"Cache-Control": "public, max-age=86400"})
    except Exception:
        log.info("tile upstream unreachable, serving fallback: %s", key)
        return Response(_fallback_tile(provider, z, x, y), media_type="image/png",
                        headers={"Cache-Control": "public, max-age=300", "X-Tile-Fallback": "1"})
