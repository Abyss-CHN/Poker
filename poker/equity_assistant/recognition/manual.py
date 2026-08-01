"""Manual fallback used until a validated table-style profile is available."""

from PIL import Image

from .base import RecognitionResult


class ManualRecognizer:
    def recognize(self, hole_cards_image: Image.Image, community_cards_image: Image.Image) -> RecognitionResult:
        del hole_cards_image, community_cards_image
        return RecognitionResult(
            hole_cards=(),
            community_cards=(),
            status="自动识牌尚未配置，请确认下方手动牌面。",
            automatic=False,
        )
