from pathlib import Path

from PIL import Image

from poker.equity_assistant.models import Card, DisplaySignature, ScreenRegion
from poker.equity_assistant.sample_export import export_sample


def test_export_contains_only_two_regions_and_metadata(tmp_path):
    sample_dir = export_sample(
        tmp_path,
        Image.new("RGB", (20, 10)),
        Image.new("RGB", (50, 10)),
        (Card.from_code("AS"), Card.from_code("KH")),
        (Card.from_code("QD"), Card.from_code("JC"), Card.from_code("2S")),
        ScreenRegion(1, 2, 20, 10),
        ScreenRegion(3, 4, 50, 10),
        DisplaySignature(1920, 1080, 1.25),
    )
    assert {path.name for path in sample_dir.iterdir()} == {
        "hole_cards.png",
        "community_cards.png",
        "labels.json",
    }
