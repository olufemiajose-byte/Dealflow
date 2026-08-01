"""Lob mail fulfillment connector slot.

External mail fulfillment is out of this build by decision. The AI mailer
generates the pieces; this slot remains for wiring letter and postcard sending
later. Activate with LOB_API_KEY.
"""
from ..config import get_settings


class LobConnector:
    def __init__(self) -> None:
        self.s = get_settings()

    @property
    def configured(self) -> bool:
        return bool(self.s.lob_api_key)

    def send_letter(self, piece: dict, recipient: dict) -> None:
        raise NotImplementedError("Mail fulfillment is a later integration. Pieces export from campaigns.")
