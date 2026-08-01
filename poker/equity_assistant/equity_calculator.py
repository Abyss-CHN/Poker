"""Pure-Python Texas Hold'em hand evaluation and equity calculation."""

from collections import Counter
from itertools import combinations
from math import comb
import random
from time import perf_counter
from typing import Iterator, Sequence, Tuple

from .models import Card, EquityRequest, EquityResult, RANKS, SUITS

HandScore = Tuple[int, ...]

CATEGORY_NAMES = (
    "high_card",
    "one_pair",
    "two_pair",
    "three_of_a_kind",
    "straight",
    "flush",
    "full_house",
    "four_of_a_kind",
    "straight_flush",
)

DECK = tuple(Card(rank, suit) for rank in RANKS for suit in SUITS)
_RANK_VALUE = {rank: value for value, rank in enumerate(RANKS, start=2)}
_DEFAULT_EXACT_LIMIT = 100_000


def _straight_high(values: Sequence[int]) -> int:
    unique = set(values)
    if 14 in unique:
        unique.add(1)
    for high in range(14, 4, -1):
        if all(value in unique for value in range(high - 4, high + 1)):
            return high
    return 0


def evaluate_five(cards: Sequence[Card]) -> HandScore:
    """Return a totally ordered score for exactly five cards.

    The first item is the category (0 high card through 8 straight flush),
    followed by category-specific kickers in descending significance.
    """
    cards = tuple(cards)
    if len(cards) != 5:
        raise ValueError("evaluate_five requires exactly five cards")
    if not all(isinstance(card, Card) for card in cards):
        raise TypeError("cards must contain Card instances")
    if len(set(cards)) != 5:
        raise ValueError("cards must not be duplicated")

    values = [_RANK_VALUE[card.rank] for card in cards]
    counts = Counter(values)
    groups = sorted(((count, value) for value, count in counts.items()), reverse=True)
    flush = len({card.suit for card in cards}) == 1
    straight_high = _straight_high(values)

    if flush and straight_high:
        return (8, straight_high)
    if groups[0][0] == 4:
        four = groups[0][1]
        kicker = max(value for value in values if value != four)
        return (7, four, kicker)
    if sorted(counts.values()) == [2, 3]:
        three = max(value for value, count in counts.items() if count == 3)
        pair = max(value for value, count in counts.items() if count == 2)
        return (6, three, pair)
    if flush:
        return (5, *sorted(values, reverse=True))
    if straight_high:
        return (4, straight_high)
    if groups[0][0] == 3:
        three = groups[0][1]
        kickers = sorted((value for value in values if value != three), reverse=True)
        return (3, three, *kickers)

    pairs = sorted((value for value, count in counts.items() if count == 2), reverse=True)
    if len(pairs) == 2:
        kicker = max(value for value, count in counts.items() if count == 1)
        return (2, pairs[0], pairs[1], kicker)
    if len(pairs) == 1:
        pair = pairs[0]
        kickers = sorted((value for value in values if value != pair), reverse=True)
        return (1, pair, *kickers)
    return (0, *sorted(values, reverse=True))


def evaluate_best(cards: Sequence[Card]) -> HandScore:
    """Evaluate the best five-card hand from five, six, or seven cards."""
    cards = tuple(cards)
    if len(cards) not in (5, 6, 7):
        raise ValueError("evaluate_best requires five, six, or seven cards")
    if not all(isinstance(card, Card) for card in cards):
        raise TypeError("cards must contain Card instances")
    if len(set(cards)) != len(cards):
        raise ValueError("cards must not be duplicated")

    values = [_RANK_VALUE[card.rank] for card in cards]
    counts = Counter(values)
    suits = {suit: [] for suit in SUITS}
    for card, value in zip(cards, values):
        suits[card.suit].append(value)

    flush_values = next(
        (sorted(suit_values, reverse=True) for suit_values in suits.values() if len(suit_values) >= 5),
        None,
    )
    if flush_values is not None:
        straight_flush_high = _straight_high(flush_values)
        if straight_flush_high:
            return (8, straight_flush_high)

    quads = sorted((value for value, count in counts.items() if count == 4), reverse=True)
    if quads:
        four = quads[0]
        return (7, four, max(value for value in values if value != four))

    trips = sorted((value for value, count in counts.items() if count >= 3), reverse=True)
    pairs = sorted((value for value, count in counts.items() if count >= 2), reverse=True)
    if trips:
        pair_candidates = [value for value in pairs if value != trips[0]]
        if pair_candidates:
            return (6, trips[0], pair_candidates[0])

    if flush_values is not None:
        return (5, *flush_values[:5])

    straight_high = _straight_high(values)
    if straight_high:
        return (4, straight_high)

    if trips:
        kickers = sorted((value for value in values if value != trips[0]), reverse=True)[:2]
        return (3, trips[0], *kickers)

    exact_pairs = sorted((value for value, count in counts.items() if count == 2), reverse=True)
    if len(exact_pairs) >= 2:
        high_pair, low_pair = exact_pairs[:2]
        kicker = max(value for value in values if value not in (high_pair, low_pair))
        return (2, high_pair, low_pair, kicker)
    if exact_pairs:
        pair = exact_pairs[0]
        kickers = sorted((value for value in values if value != pair), reverse=True)[:3]
        return (1, pair, *kickers)
    return (0, *sorted(values, reverse=True)[:5])


def category_name(score: HandScore) -> str:
    """Return the conventional name for an evaluator score."""
    if not score or not isinstance(score[0], int) or not 0 <= score[0] < len(CATEGORY_NAMES):
        raise ValueError("invalid hand score")
    return CATEGORY_NAMES[score[0]]


def _remaining_deck(request: EquityRequest) -> Tuple[Card, ...]:
    known = set(request.hole_cards + request.community_cards)
    return tuple(card for card in DECK if card not in known)


def _river_assignment_count(
    cards_available: int, opponent_count: int, stop_after: int
) -> int:
    total = 1
    for opponent_index in range(opponent_count):
        total *= comb(cards_available - 2 * opponent_index, 2)
        if total > stop_after:
            break
    return total


def _exact_opponent_hands(
    remaining: Tuple[Card, ...], opponent_count: int
) -> Iterator[Tuple[Tuple[Card, Card], ...]]:
    if opponent_count == 0:
        yield ()
        return
    for hand in combinations(remaining, 2):
        hand_set = set(hand)
        rest = tuple(card for card in remaining if card not in hand_set)
        for following_hands in _exact_opponent_hands(rest, opponent_count - 1):
            yield (hand,) + following_hands


def _score_sample(
    hero_score: HandScore,
    board: Tuple[Card, ...],
    opponent_hands: Sequence[Sequence[Card]],
) -> Tuple[int, int, int, float]:
    scores = [hero_score]
    scores.extend(evaluate_best(tuple(hand) + board) for hand in opponent_hands)
    best = max(scores)
    if hero_score != best:
        return 0, 0, 1, 0.0
    winner_count = sum(score == best for score in scores)
    if winner_count == 1:
        return 1, 0, 0, 1.0
    return 0, 1, 0, 1.0 / winner_count


def calculate_equity(
    request: EquityRequest, *, exact_enumeration_limit: int = _DEFAULT_EXACT_LIMIT
) -> EquityResult:
    """Calculate hero equity against independent random legal opponent hands.

    River requests use exact opponent-hand enumeration when the number of
    labelled assignments does not exceed ``exact_enumeration_limit``. Other
    streets, and larger river tables, use seeded Monte Carlo sampling.
    """
    if not isinstance(request, EquityRequest):
        raise TypeError("request must be an EquityRequest")
    if isinstance(exact_enumeration_limit, bool) or not isinstance(exact_enumeration_limit, int):
        raise TypeError("exact_enumeration_limit must be an integer")
    if exact_enumeration_limit < 0:
        raise ValueError("exact_enumeration_limit must be non-negative")

    started = perf_counter()
    remaining = _remaining_deck(request)
    is_exact = (
        len(request.community_cards) == 5
        and _river_assignment_count(
            len(remaining), request.opponent_count, exact_enumeration_limit
        )
        <= exact_enumeration_limit
    )

    wins = ties = losses = 0
    equity_total = 0.0
    samples = 0

    if is_exact:
        board = request.community_cards
        hero_score = evaluate_best(request.hole_cards + board)
        sample_hands = _exact_opponent_hands(remaining, request.opponent_count)
        for opponent_hands in sample_hands:
            win, tie, loss, equity = _score_sample(hero_score, board, opponent_hands)
            wins += win
            ties += tie
            losses += loss
            equity_total += equity
            samples += 1
        method = "exact"
        result_seed = None
    else:
        rng = random.Random(request.seed)
        board_cards_needed = 5 - len(request.community_cards)
        cards_needed = request.opponent_count * 2 + board_cards_needed
        for _ in range(request.simulations):
            dealt = rng.sample(remaining, cards_needed)
            opponent_hands = [
                dealt[index * 2 : index * 2 + 2]
                for index in range(request.opponent_count)
            ]
            board = request.community_cards + tuple(dealt[request.opponent_count * 2 :])
            hero_score = evaluate_best(request.hole_cards + board)
            win, tie, loss, equity = _score_sample(hero_score, board, opponent_hands)
            wins += win
            ties += tie
            losses += loss
            equity_total += equity
            samples += 1
        method = "monte_carlo"
        result_seed = request.seed

    elapsed_ms = (perf_counter() - started) * 1000.0
    return EquityResult(
        win_probability=wins / samples,
        tie_probability=ties / samples,
        loss_probability=losses / samples,
        equity=equity_total / samples,
        samples=samples,
        elapsed_ms=elapsed_ms,
        calculation_method=method,
        seed=result_seed,
    )


class EquityCalculator:
    """Small object-oriented facade for callers that prefer an injectable service."""

    def __init__(self, exact_enumeration_limit: int = _DEFAULT_EXACT_LIMIT) -> None:
        if isinstance(exact_enumeration_limit, bool) or not isinstance(exact_enumeration_limit, int):
            raise TypeError("exact_enumeration_limit must be an integer")
        if exact_enumeration_limit < 0:
            raise ValueError("exact_enumeration_limit must be non-negative")
        self.exact_enumeration_limit = exact_enumeration_limit

    def calculate(self, request: EquityRequest) -> EquityResult:
        return calculate_equity(
            request, exact_enumeration_limit=self.exact_enumeration_limit
        )
