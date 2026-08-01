from dataclasses import FrozenInstanceError

import pytest

from poker.equity_assistant.models import (
    Card,
    DisplaySignature,
    EquityRequest,
    EquityResult,
    ScreenRegion,
)


def cards(*codes):
    return tuple(Card.from_code(code) for code in codes)


def test_card_normalizes_and_is_immutable():
    card = Card("10", "h")
    assert card.code == "TH"
    assert str(Card.from_code(" as ")) == "AS"
    with pytest.raises(FrozenInstanceError):
        card.rank = "A"


@pytest.mark.parametrize(
    "factory",
    [
        lambda: Card("1", "S"),
        lambda: Card("A", "X"),
        lambda: Card.from_code("ACE"),
        lambda: ScreenRegion(0, 0, 0, 10),
        lambda: DisplaySignature(1920, 1080, 0),
        lambda: EquityRequest(cards("AS", "AS")),
        lambda: EquityRequest(cards("AS", "KS"), cards("2C")),
        lambda: EquityRequest(cards("AS", "KS"), opponent_count=0),
        lambda: EquityRequest(cards("AS", "KS"), simulations=0),
    ],
)
def test_invalid_models_are_rejected(factory):
    with pytest.raises((TypeError, ValueError)):
        factory()


def test_region_and_display_models_support_expected_values():
    region = ScreenRegion(-120, 30, 100, 80)
    display = DisplaySignature(1920, 1080, 1.25)
    assert (region.right, region.bottom) == (-20, 110)
    assert display.scale_factor == 1.25


def test_request_copies_sequences_to_immutable_tuples():
    hole = list(cards("AS", "KS"))
    board = list(cards("2C", "3D", "4H"))
    request = EquityRequest(hole, board, seed=7)
    hole[0] = Card.from_code("QS")
    board.clear()
    assert request.hole_cards == cards("AS", "KS")
    assert request.community_cards == cards("2C", "3D", "4H")


def test_equity_result_validates_accounting():
    result = EquityResult(0.4, 0.2, 0.4, 0.5, 100, 1.2, "monte_carlo", 3)
    assert result.samples == 100
    with pytest.raises(ValueError, match="sum to 1"):
        EquityResult(0.4, 0.2, 0.3, 0.5, 100, 1.2, "monte_carlo")
