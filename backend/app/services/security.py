"""Central SSRF, secret, and production fail-closed helpers."""
from __future__ import annotations

import ipaddress
import os
import socket
from urllib.parse import urlparse

BLOCKED_HOSTS = {
    "localhost", "127.0.0.1", "::1", "0.0.0.0",
    "metadata.google.internal", "metadata.google.com",
}
METADATA_IPS = {"169.254.169.254", "169.254.170.2", "fd00:ec2::254"}


def is_production() -> bool:
    env = (os.environ.get("ENV") or os.environ.get("APP_ENV") or "development").strip().lower()
    return env in {"production", "prod"}


def require_connector_secret() -> None:
    if not is_production():
        return
    secret = (os.environ.get("CONNECTOR_SECRET") or "").strip()
    if not secret or secret in {"change-me-in-production", "change-me-to-a-long-random-connector-secret"}:
        raise RuntimeError("CONNECTOR_SECRET is required in production. Refusing to start with a fallback key.")


def _blocked_ip(ip: ipaddress._BaseAddress) -> bool:
    if str(ip) in METADATA_IPS:
        return True
    return bool(
        ip.is_private or ip.is_loopback or ip.is_reserved or ip.is_link_local
        or ip.is_multicast or ip.is_unspecified
    )


def resolve_public_ips(host: str) -> list[str]:
    infos = socket.getaddrinfo(host, None)
    addresses = []
    for info in infos:
        addr = info[4][0]
        ip = ipaddress.ip_address(addr)
        if _blocked_ip(ip):
            raise ValueError(f"Host resolves to a blocked address: {addr}")
        addresses.append(addr)
    if not addresses:
        raise ValueError("Host did not resolve.")
    return addresses


def assert_public_http_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        raise ValueError("A URL is required.")
    if not raw.startswith("http"):
        raw = "https://" + raw
    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only public http(s) URLs are allowed.")
    host = parsed.hostname.lower().rstrip(".")
    if host in BLOCKED_HOSTS or host.endswith(".local") or host.endswith(".internal"):
        raise ValueError("Loopback, local, and metadata hosts are blocked.")
    try:
        ip = ipaddress.ip_address(host)
        if _blocked_ip(ip):
            raise ValueError("Private, loopback, link-local, and metadata IPs are blocked.")
    except ValueError as exc:
        if "blocked" in str(exc) or "Private" in str(exc):
            raise
    resolve_public_ips(host)
    return raw


def assert_outbound_https_url(url: str) -> str:
    checked = assert_public_http_url(url)
    parsed = urlparse(checked)
    # Recheck after DNS to catch rebinding between parse and connect.
    resolve_public_ips(parsed.hostname or "")
    return checked
