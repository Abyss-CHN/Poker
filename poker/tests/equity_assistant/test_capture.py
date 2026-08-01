from PIL import Image
import pytest

from poker.equity_assistant.models import ScreenRegion
from poker.equity_assistant.screen_capture import StaticScreenCapture
from poker.equity_assistant.recognition.segmentation import RelativeSlot, split_slots


def test_static_capture_supports_negative_virtual_origin():
    image = Image.new("RGB", (200, 100), "white")
    image.putpixel((10, 10), (255, 0, 0))
    capture = StaticScreenCapture(image, virtual_origin_x=-100, virtual_origin_y=-50)
    result = capture.capture(ScreenRegion(-90, -40, 20, 20))
    assert result.size == (20, 20)
    assert result.getpixel((0, 0)) == (255, 0, 0)


def test_static_capture_rejects_out_of_bounds():
    capture = StaticScreenCapture(Image.new("RGB", (100, 100)))
    with pytest.raises(ValueError):
        capture.capture(ScreenRegion(-1, 0, 10, 10))


def test_relative_slot_segmentation():
    image = Image.new("RGB", (100, 40))
    parts = split_slots(image, (RelativeSlot(0, 0, 0.5, 1), RelativeSlot(0.5, 0, 1, 1)))
    assert [part.size for part in parts] == [(50, 40), (50, 40)]
