from dataclasses import replace
import json

from poker.equity_assistant.config import AssistantConfig, ConfigStore
from poker.equity_assistant.models import DisplaySignature, ScreenRegion


def test_config_round_trip(tmp_path):
    store = ConfigStore(tmp_path / "config.json")
    expected = AssistantConfig(
        hole_cards_region=ScreenRegion(-20, 30, 100, 50),
        community_cards_region=ScreenRegion(200, 100, 400, 90),
        display_signature=DisplaySignature(3200, 1080, 1.25),
        opponent_count=3,
        simulations=50_000,
        seed=42,
    )
    store.save(expected)
    assert store.load() == expected


def test_corrupt_config_falls_back(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("not-json", encoding="utf-8")
    assert ConfigStore(path).load() == AssistantConfig()


def test_region_invalidation():
    config = AssistantConfig(
        hole_cards_region=ScreenRegion(0, 0, 10, 10),
        display_signature=DisplaySignature(100, 100),
    )
    invalidated = config.with_regions_invalidated()
    assert invalidated.hole_cards_region is None
    assert invalidated.display_signature is None
