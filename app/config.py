"""Configuration shared by manual and systemd runs."""
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCAL_MODELS = ("llama3.2:1b", "llama3.2", "llama3.2:3b", "tinyllama")


@dataclass(frozen=True)
class Settings:
    database: Path = ROOT / "data" / "app.db"
    model: str = "llama3.2:1b"
    timeout: float = 300

    def __post_init__(self):
        if self.model not in LOCAL_MODELS:
            raise ValueError(f"Choose a local OLLAMA_MODEL from {LOCAL_MODELS}")
        if not 0 < self.timeout <= 1800:
            raise ValueError("OLLAMA_TIMEOUT must be between 0 (exclusive) and 1800 seconds.")

    @classmethod
    def from_env(cls):
        path = Path(os.getenv("APP_DB_PATH", str(cls.database))).expanduser()
        # A relative path always refers to the project, even after a service restart.
        return cls(
            database=(ROOT / path).resolve(),
            model=os.getenv("OLLAMA_MODEL", cls.model).strip(),
            timeout=float(os.getenv("OLLAMA_TIMEOUT", str(cls.timeout))),
        )
