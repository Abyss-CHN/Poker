"""Privacy-preserving export of labelled ROI samples."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Sequence

from PIL import Image

from .models import Card, DisplaySignature, ScreenRegion


def export_sample(
    destination: Path,
    hole_cards_image: Image.Image,
    community_cards_image: Image.Image,
    hole_cards: Sequence[Card],
    community_cards: Sequence[Card],
    hole_cards_region: ScreenRegion,
    community_cards_region: ScreenRegion,
    display_signature: DisplaySignature,
) -> Path:
    """Save only the two selected regions plus their corrected labels."""
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    sample_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    sample_dir = destination / sample_id
    sample_dir.mkdir()

    hole_cards_image.save(sample_dir / "hole_cards.png", format="PNG")
    community_cards_image.save(sample_dir / "community_cards.png", format="PNG")
    metadata = {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "hole_cards": [card.code for card in hole_cards],
        "community_cards": [card.code for card in community_cards],
        "hole_cards_region": vars(hole_cards_region),
        "community_cards_region": vars(community_cards_region),
        "display": vars(display_signature),
        "privacy": "Only the two explicitly selected regions are included.",
    }
    with (sample_dir / "labels.json").open("w", encoding="utf-8") as labels_file:
        json.dump(metadata, labels_file, indent=2, ensure_ascii=False)
        labels_file.write("\n")
    return sample_dir
