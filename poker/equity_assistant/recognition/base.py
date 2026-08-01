"""Interfaces shared by card recognition implementations."""

from dataclasses import dataclass
from math import isfinite
from typing import Optional, Protocol, Tuple

from PIL import Image

from ..models import Card


@dataclass(frozen=True)
class CardPrediction:
    card: Optional[Card]
    confidence: float
    bounding_box: Tuple[int, int, int, int]

    def __post_init__(self) -> None:
        if self.card is not None and not isinstance(self.card, Card):
            raise TypeError("card must be a Card or None")
        if isinstance(self.confidence, bool) or not isinstance(self.confidence, (int, float)):
            raise TypeError("confidence must be a number")
        if not isfinite(self.confidence) or not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")
        if len(self.bounding_box) != 4 or any(
            isinstance(value, bool) or not isinstance(value, int) for value in self.bounding_box
        ):
            raise TypeError("bounding_box must contain four integers")
        left, top, right, bottom = self.bounding_box
        if left > right or top > bottom:
            raise ValueError("bounding_box coordinates must be ordered")


@dataclass(frozen=True)
class RecognitionResult:
    hole_cards: Tuple[CardPrediction, ...]
    community_cards: Tuple[CardPrediction, ...]
    status: str
    automatic: bool

    def __post_init__(self) -> None:
        if len(self.hole_cards) > 2 or len(self.community_cards) > 5:
            raise ValueError("recognition returned too many cards")
        predictions = self.hole_cards + self.community_cards
        cards = [prediction.card for prediction in predictions if prediction.card is not None]
        if len(cards) != len(set(cards)):
            raise ValueError("recognized cards must not be duplicated")
        if not isinstance(self.status, str) or not self.status:
            raise ValueError("status must be a non-empty string")
        if not isinstance(self.automatic, bool):
            raise TypeError("automatic must be a boolean")


class CardRecognizer(Protocol):
    def recognize(self, hole_cards_image: Image.Image, community_cards_image: Image.Image) -> RecognitionResult:
        """Recognize cards from exactly two configured ROI images."""
