"""Project paths and source configuration shared by the pipeline jobs."""

from pathlib import Path

import yaml

# src/pipeline/common/config.py -> the project root is three folders up
PROJECT_ROOT = Path(__file__).resolve().parents[3]
CONFIG_FILE = PROJECT_ROOT / "config" / "sources.yml"
LAKEHOUSE_DIR = PROJECT_ROOT / "lakehouse"


def load_sources() -> dict:
    """Sources declared in config/sources.yml, by name."""
    with open(CONFIG_FILE, encoding="utf-8") as f:
        return yaml.safe_load(f)["sources"]


def table_path(layer: str, name: str) -> str:
    """Location of a Delta table, for example lakehouse/bronze/orders."""
    return str(LAKEHOUSE_DIR / layer / name)