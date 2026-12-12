from dataclasses import dataclass
import os
from pathlib import Path
import tomllib


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.toml"


@dataclass(frozen=True)
class AppConfig:
    dataset_path: Path
    database_path: Path
    output_dir: Path
    top_k: int
    preview_rows: int


def load_config(path: str | Path | None = None) -> AppConfig:
    config_path = Path(path if path is not None else os.getenv("SUPERMARKET_CONFIG", CONFIG_PATH)).resolve()
    try:
        with config_path.open("rb") as file:
            document = tomllib.load(file)
        settings = document["defaults"]
        paths = document["paths"]
        files = [paths[key] for key in ("dataset", "database", "output")]
        numbers = [settings[key] for key in ("top_k", "preview_rows")]
    except OSError as error:
        raise ValueError("Could not open the application configuration file.") from error
    except (KeyError, TypeError, tomllib.TOMLDecodeError) as error:
        raise ValueError("Check the [paths] and [defaults] settings in the configuration file.") from error

    if any(not isinstance(value, str) or not value.strip() for value in files):
        raise ValueError("Dataset, database and output paths must be non-empty text.")
    if any(type(value) is not int or value < 1 for value in numbers):
        raise ValueError("Default Top-K and preview rows must be positive integers.")

    dataset_path, database_path, output_dir = [config_path.parent / file for file in files]
    if dataset_path.resolve() == database_path.resolve():
        raise ValueError("Use separate files for the source CSV and database.")
    return AppConfig(dataset_path, database_path, output_dir, *numbers)
