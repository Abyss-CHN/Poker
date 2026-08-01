import pytest

from poker.equity_assistant import Card, EquityRequest, calculate_equity


def cards(*codes):
    return tuple(Card.from_code(code) for code in codes)


@pytest.mark.parametrize(
    ("board", "simulations"),
    [
        ((), 300),
        (("2C", "7D", "9H"), 250),
        (("2C", "7D", "9H", "TS"), 200),
    ],
)
def test_non_river_streets_use_requested_monte_carlo_samples(board, simulations):
    request = EquityRequest(
        cards("AS", "KS"),
        cards(*board),
        opponent_count=2,
        simulations=simulations,
        seed=1234,
    )
    result = calculate_equity(request)
    assert result.calculation_method == "monte_carlo"
    assert result.samples == simulations
    assert result.seed == 1234
    assert result.win_probability + result.tie_probability + result.loss_probability == pytest.approx(1)
    assert result.elapsed_ms >= 0


def test_seed_makes_simulated_results_deterministic():
    request = EquityRequest(cards("AS", "KS"), opponent_count=3, simulations=700, seed=9)
    first = calculate_equity(request)
    second = calculate_equity(request)
    assert (
        first.win_probability,
        first.tie_probability,
        first.loss_probability,
        first.equity,
        first.samples,
    ) == (
        second.win_probability,
        second.tie_probability,
        second.loss_probability,
        second.equity,
        second.samples,
    )


def test_river_heads_up_is_exact_and_ignores_simulation_count_and_seed():
    request = EquityRequest(
        cards("AS", "KS"),
        cards("QS", "JS", "TS", "2D", "3C"),
        opponent_count=1,
        simulations=3,
        seed=99,
    )
    result = calculate_equity(request)
    assert result.calculation_method == "exact"
    assert result.samples == 990  # C(45, 2)
    assert result.seed is None
    assert result.win_probability == 1
    assert result.tie_probability == 0
    assert result.loss_probability == 0
    assert result.equity == 1


def test_shared_board_tie_counts_all_players_and_splits_equity():
    request = EquityRequest(
        cards("2C", "3D"),
        cards("AS", "KS", "QS", "JS", "TS"),
        opponent_count=2,
        simulations=200,
        seed=4,
    )
    # Force Monte Carlo to keep this focused and quick; every legal deal is a
    # three-way tie on the royal-flush board.
    result = calculate_equity(request, exact_enumeration_limit=0)
    assert result.win_probability == 0
    assert result.tie_probability == 1
    assert result.loss_probability == 0
    assert result.equity == pytest.approx(1 / 3)


def test_partial_multiway_tie_splits_only_among_actual_winners(monkeypatch):
    # Hero and opponent 1 share the best score; opponent 2 loses. This tests
    # the accounting independently of random deal frequency.
    from poker.equity_assistant import equity_calculator as module

    scores = iter([(4, 14), (1, 2)])
    monkeypatch.setattr(module, "evaluate_best", lambda unused: next(scores))
    win, tie, loss, equity = module._score_sample(
        (4, 14), cards("2C", "3D", "4H", "5S", "9C"), [cards("6C", "7C"), cards("8C", "TC")]
    )
    assert (win, tie, loss) == (0, 1, 0)
    assert equity == 0.5


def test_large_multiway_river_falls_back_to_monte_carlo():
    request = EquityRequest(
        cards("AH", "AD"),
        cards("2C", "3D", "4H", "5S", "9C"),
        opponent_count=2,
        simulations=25,
        seed=1,
    )
    result = calculate_equity(request)
    assert result.calculation_method == "monte_carlo"
    assert result.samples == 25
