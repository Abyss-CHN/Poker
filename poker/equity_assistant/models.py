"""Immutable domain models for the standalone equity assistant."""

from dataclasses import dataclass
from math import isfinite
from typing import Optional, Tuple

RANKS = "23456789TJQKA"
SUITS = "CDHS"


def _require_int(value: object, name: str, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer")
    if value < minimum:
        raise ValueError(f"{name} must be at least {minimum}")
    return value


def _require_signed_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer")
    return value


@dataclass(frozen=True, order=True)
class Card:
    """A standard playing card, represented by rank and suit."""

    rank: str
    suit: str

    def __post_init__(self) -> None:
        if not isinstance(self.rank, str) or not isinstance(self.suit, str):
            raise TypeError("card rank and suit must be strings")
        rank = self.rank.upper()
        suit = self.suit.upper()
        if rank == "10":
            rank = "T"
        if rank not in RANKS:
            raise ValueError(f"invalid card rank: {self.rank!r}")
        if suit not in SUITS:
            raise ValueError(f"invalid card suit: {self.suit!r}")
        object.__setattr__(self, "rank", rank)
        object.__setattr__(self, "suit", suit)

    @classmethod
    def from_code(cls, code: str) -> "Card":
        """Create a card from notation such as ``AS`` or ``10h``."""
        if not isinstance(code, str):
            raise TypeError("card code must be a string")
        normalized = code.strip().upper()
        if len(normalized) == 3 and normalized.startswith("10"):
            normalized = "T" + normalized[2]
        if len(normalized) != 2:
            raise ValueError(f"invalid card code: {code!r}")
        return cls(normalized[0], normalized[1])

    @property
    def code(self) -> str:
        return self.rank + self.suit

    def __str__(self) -> str:
        return self.code


@dataclass(frozen=True)
class ScreenRegion:
    """An absolute screen rectangle; coordinates may be negative on multi-display setups."""

    x: int
    y: int
    width: int
    height: int

    def __post_init__(self) -> None:
        _require_signed_int(self.x, "x")
        _require_signed_int(self.y, "y")
        _require_int(self.width, "width", 1)
        _require_int(self.height, "height", 1)

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height


@dataclass(frozen=True)
class DisplaySignature:
    """Display properties against which saved screen regions were selected."""

    width: int
    height: int
    scale_factor: float = 1.0
    origin_x: int = 0
    origin_y: int = 0
    screens: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_int(self.width, "width", 1)
        _require_int(self.height, "height", 1)
        _require_signed_int(self.origin_x, "origin_x")
        _require_signed_int(self.origin_y, "origin_y")
        if not isinstance(self.screens, tuple) or not all(isinstance(item, str) for item in self.screens):
            raise TypeError("screens must be a tuple of strings")
        if isinstance(self.scale_factor, bool) or not isinstance(self.scale_factor, (int, float)):
            raise TypeError("scale_factor must be a number")
        if not isfinite(self.scale_factor) or self.scale_factor <= 0:
            raise ValueError("scale_factor must be finite and positive")
        object.__setattr__(self, "scale_factor", float(self.scale_factor))


@dataclass(frozen=True)
class EquityRequest:
    """Validated inputs for a random-opponent Texas Hold'em equity calculation."""

    hole_cards: Tuple[Card, Card]
    community_cards: Tuple[Card, ...] = ()
    opponent_count: int = 1
    simulations: int = 20_000
    seed: Optional[int] = None

    def __post_init__(self) -> None:
        hole_cards = tuple(self.hole_cards)
        community_cards = tuple(self.community_cards)
        if len(hole_cards) != 2:
            raise ValueError("exactly two hole cards are required")
        if len(community_cards) not in (0, 3, 4, 5):
            raise ValueError("community card count must be 0, 3, 4, or 5")
        if not all(isinstance(card, Card) for card in hole_cards + community_cards):
            raise TypeError("hole_cards and community_cards must contain Card instances")
        known_cards = hole_cards + community_cards
        if len(set(known_cards)) != len(known_cards):
            raise ValueError("cards must not be duplicated")
        _require_int(self.opponent_count, "opponent_count", 1)
        _require_int(self.simulations, "simulations", 1)
        if self.seed is not None:
            _require_int(self.seed, "seed")
        unknown_needed = self.opponent_count * 2 + (5 - len(community_cards))
        if unknown_needed > 52 - len(known_cards):
            raise ValueError("not enough cards remain for the requested opponents")
        object.__setattr__(self, "hole_cards", hole_cards)
        object.__setattr__(self, "community_cards", community_cards)


@dataclass(frozen=True)
class EquityResult:
    """Aggregate equity statistics from exact enumeration or Monte Carlo sampling."""

    win_probability: float
    tie_probability: float
    loss_probability: float
    equity: float
    samples: int
    elapsed_ms: float
    calculation_method: str
    seed: Optional[int] = None

    def __post_init__(self) -> None:
        probabilities = (
            self.win_probability,
            self.tie_probability,
            self.loss_probability,
            self.equity,
        )
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in probabilities):
            raise TypeError("probabilities and equity must be numbers")
        if any(not isfinite(value) or not 0.0 <= value <= 1.0 for value in probabilities):
            raise ValueError("probabilities and equity must be finite values between 0 and 1")
        if abs(sum(probabilities[:3]) - 1.0) > 1e-9:
            raise ValueError("win, tie, and loss probabilities must sum to 1")
        _require_int(self.samples, "samples", 1)
        if isinstance(self.elapsed_ms, bool) or not isinstance(self.elapsed_ms, (int, float)):
            raise TypeError("elapsed_ms must be a number")
        if not isfinite(self.elapsed_ms) or self.elapsed_ms < 0:
            raise ValueError("elapsed_ms must be finite and non-negative")
        if self.calculation_method not in ("monte_carlo", "exact"):
            raise ValueError("calculation_method must be 'monte_carlo' or 'exact'")
        if self.seed is not None:
            _require_int(self.seed, "seed")
