"""Local, versioned configuration for the equity assistant."""

from dataclasses import dataclass, replace
import json
import os
from pathlib import Path
from typing import Optional

from .models import DisplaySignature, ScreenRegion

SCHEMA_VERSION = 1


@dataclass(frozen=True)
class AssistantConfig:
    """Persisted user preferences and screen regions."""

    hole_cards_region: Optional[ScreenRegion] = None
    community_cards_region: Optional[ScreenRegion] = None
    display_signature: Optional[DisplaySignature] = None
    opponent_count: int = 1
    simulations: int = 20_000
    seed: Optional[int] = None

    def __post_init__(self) -> None:
        if not 1 <= self.opponent_count <= 9:
            raise ValueError("opponent_count must be between 1 and 9")
        if not 100 <= self.simulations <= 2_000_000:
            raise ValueError("simulations must be between 100 and 2,000,000")
        if self.seed is not None and self.seed < 0:
            raise ValueError("seed must be non-negative")

    def with_regions_invalidated(self) -> "AssistantConfig":
        return replace(
            self,
            hole_cards_region=None,
            community_cards_region=None,
            display_signature=None,
        )


def default_config_path() -> Path:
    """Return the per-user config location without requiring a writable install folder."""
    try:
        from PyQt6.QtCore import QStandardPaths

        base = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppConfigLocation
        )
        if base:
            return Path(base) / "config.json"
    except (ImportError, RuntimeError):
        pass

    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "DeeperMindEquityAssistant" / "config.json"


def _region_to_dict(region: Optional[ScreenRegion]):
    if region is None:
        return None
    return {
        "x": region.x,
        "y": region.y,
        "width": region.width,
        "height": region.height,
    }


def _signature_to_dict(signature: Optional[DisplaySignature]):
    if signature is None:
        return None
    return {
        "width": signature.width,
        "height": signature.height,
        "scale_factor": signature.scale_factor,
        "origin_x": signature.origin_x,
        "origin_y": signature.origin_y,
        "screens": list(signature.screens),
    }


def config_to_dict(config: AssistantConfig) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "hole_cards_region": _region_to_dict(config.hole_cards_region),
        "community_cards_region": _region_to_dict(config.community_cards_region),
        "display_signature": _signature_to_dict(config.display_signature),
        "opponent_count": config.opponent_count,
        "simulations": config.simulations,
        "seed": config.seed,
    }


def config_from_dict(data: dict) -> AssistantConfig:
    if not isinstance(data, dict):
        raise ValueError("configuration must be a JSON object")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("unsupported configuration version")

    def region(value):
        return None if value is None else ScreenRegion(**value)

    signature_data = data.get("display_signature")
    if signature_data is not None and "screens" in signature_data:
        signature_data = dict(signature_data)
        signature_data["screens"] = tuple(signature_data["screens"])
    signature = None if signature_data is None else DisplaySignature(**signature_data)
    return AssistantConfig(
        hole_cards_region=region(data.get("hole_cards_region")),
        community_cards_region=region(data.get("community_cards_region")),
        display_signature=signature,
        opponent_count=int(data.get("opponent_count", 1)),
        simulations=int(data.get("simulations", 20_000)),
        seed=data.get("seed"),
    )


class ConfigStore:
    """Read and atomically update an assistant configuration file."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path is not None else default_config_path()

    def load(self) -> AssistantConfig:
        try:
            with self.path.open("r", encoding="utf-8") as config_file:
                return config_from_dict(json.load(config_file))
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return AssistantConfig()

    def save(self, config: AssistantConfig) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.path.with_suffix(self.path.suffix + ".tmp")
        with temporary_path.open("w", encoding="utf-8") as config_file:
            json.dump(config_to_dict(config), config_file, indent=2, ensure_ascii=False)
            config_file.write("\n")
        os.replace(temporary_path, self.path)
