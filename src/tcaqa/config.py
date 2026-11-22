"""Load and validate the foundation CLI settings."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


@dataclass(frozen=True)
class Config:
    log_level: str = "INFO"


def load_config(path: Path | None = None) -> Config:
    defaults = Config()
    if path is None:
        return defaults

    try:
        with path.open("rb") as file:
            values = tomllib.load(file)
    except OSError as error:
        raise ValueError(
            f"cannot read configuration {path} ({error.strerror})"
        ) from error
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise ValueError(f"invalid TOML in configuration {path} ({error})") from error

    unknown_keys = values.keys() - {"log_level"}
    if unknown_keys:
        raise ValueError(
            f"unknown configuration keys ({', '.join(sorted(unknown_keys))})"
        )

    log_level = values.get("log_level", defaults.log_level)
    if not isinstance(log_level, str) or log_level not in _LOG_LEVELS:
        raise ValueError(f"log_level must be one of {', '.join(_LOG_LEVELS)}")

    return Config(log_level=log_level)
