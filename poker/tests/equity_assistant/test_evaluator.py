import pytest

from poker.equity_assistant.equity_calculator import (
    category_name,
    evaluate_best,
    evaluate_five,
)
from poker.equity_assistant.models import Card


def cards(*codes):
    return tuple(Card.from_code(code) for code in codes)


@pytest.mark.parametrize(
    ("codes", "category"),
    [
        (("AS", "KD", "9H", "5C", "3D"), "high_card"),
        (("AS", "AD", "9H", "5C", "3D"), "one_pair"),
        (("AS", "AD", "9H", "9C", "3D"), "two_pair"),
        (("AS", "AD", "AH", "5C", "3D"), "three_of_a_kind"),
        (("9S", "8D", "7H", "6C", "5D"), "straight"),
        (("AS", "JS", "9S", "5S", "3S"), "flush"),
        (("AS", "AD", "AH", "5C", "5D"), "full_house"),
        (("AS", "AD", "AH", "AC", "3D"), "four_of_a_kind"),
        (("9S", "8S", "7S", "6S", "5S"), "straight_flush"),
    ],
)
def test_all_five_card_categories(codes, category):
    assert category_name(evaluate_five(cards(*codes))) == category


def test_wheel_is_five_high_and_loses_to_six_high_straight():
    wheel = evaluate_five(cards("AS", "2D", "3H", "4C", "5S"))
    six_high = evaluate_five(cards("2S", "3D", "4H", "5C", "6S"))
    assert wheel == (4, 5)
    assert six_high > wheel


def test_wheel_straight_flush_is_detected():
    assert evaluate_five(cards("AS", "2S", "3S", "4S", "5S")) == (8, 5)


def test_best_five_uses_correct_full_house_from_two_trips():
    score = evaluate_best(cards("AS", "AD", "AH", "KS", "KD", "KH", "2C"))
    assert score == (6, 14, 13)


def test_best_five_flush_uses_only_top_five_cards():
    score = evaluate_best(cards("AS", "QS", "9S", "7S", "4S", "3S", "2D"))
    assert score == (5, 14, 12, 9, 7, 4)


def test_duplicate_cards_and_wrong_sizes_are_rejected():
    with pytest.raises(ValueError, match="duplicated"):
        evaluate_five(cards("AS", "AS", "3H", "4C", "5S"))
    with pytest.raises(ValueError, match="five, six, or seven"):
        evaluate_best(cards("AS", "KS", "QS", "JS"))
