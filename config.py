import sys
from dataclasses import dataclass
from pathlib import Path


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


BASE_DIR = get_base_dir()


@dataclass
class Config:
    db_path: str = str(BASE_DIR / "synergy_support.db")
    temp_dir: str = str(BASE_DIR / "temp_audio")
    language: str = "ru-RU"


config = Config()