"""Regrid connector slot. Alternate to DataTree, kept intact for wiring.

Same normalized shape as services/datatree.py. Activate by setting
REGRID_API_KEY and routing property search through this slot.
"""
from typing import Any

from ..config import get_settings


class RegridConnector:
    def __init__(self) -> None:
        self.s = get_settings()

    @property
    def configured(self) -> bool:
        return bool(self.s.regrid_api_key)

    def search(self, params: dict[str, Any]) -> dict[str, Any] | None:
        # Wiring point: https://app.regrid.com/api endpoint for parcel search,
        # normalized to the properties shape used by services/datatree.py.
        return None
