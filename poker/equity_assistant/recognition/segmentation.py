"""Fixed relative card-slot segmentation for a single table style."""

from dataclasses import dataclass
from typing import Iterable, Tuple

from PIL import Image


@dataclass(frozen=True)
class RelativeSlot:
    left: float
    top: float
    right: float
    bottom: float

    def __post_init__(self) -> None:
        if not (0.0 <= self.left < self.right <= 1.0):
            raise ValueError("slot horizontal coordinates must be ordered within 0..1")
        if not (0.0 <= self.top < self.bottom <= 1.0):
            raise ValueError("slot vertical coordinates must be ordered within 0..1")

    def crop(self, image: Image.Image) -> Image.Image:
        box = (
            round(self.left * image.width),
            round(self.top * image.height),
            round(self.right * image.width),
            round(self.bottom * image.height),
        )
        return image.crop(box)


def split_slots(image: Image.Image, slots: Iterable[RelativeSlot]) -> Tuple[Image.Image, ...]:
    return tuple(slot.crop(image) for slot in slots)


def evenly_spaced_slots(count: int, gap_ratio: float = 0.02) -> Tuple[RelativeSlot, ...]:
    if count < 1:
        raise ValueError("count must be positive")
    if not 0.0 <= gap_ratio < 1.0 / count:
        raise ValueError("gap_ratio is too large")
    width = (1.0 - gap_ratio * (count - 1)) / count
    slots = []
    for index in range(count):
        left = index * (width + gap_ratio)
        right = 1.0 if index == count - 1 else left + width
        slots.append(RelativeSlot(left, 0.0, min(right, 1.0), 1.0))
    return tuple(slots)
