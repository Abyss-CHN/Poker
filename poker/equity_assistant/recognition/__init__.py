"""Card recognition extension points for the equity assistant."""

from .base import CardPrediction, CardRecognizer, RecognitionResult
from .manual import ManualRecognizer
from .segmentation import RelativeSlot, evenly_spaced_slots, split_slots

__all__ = [
    "CardPrediction",
    "CardRecognizer",
    "ManualRecognizer",
    "RecognitionResult",
    "RelativeSlot",
    "evenly_spaced_slots",
    "split_slots",
]
