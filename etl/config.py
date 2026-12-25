"""All settings in one place, so no other file has hidden "magic" values."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

START_URL = "https://books.toscrape.com/catalogue/page-1.html"
USER_AGENT = "StudentETL/1.0 (learning project)"
TIMEOUT_SECONDS = 15
MAX_ATTEMPTS = 3
DELAY_SECONDS = 0.5   # be polite: pause between pages
MAX_PAGES = 60        # safety stop so a bad "next" link cannot loop for ever
MIN_RECORDS = 100     # the task asks for at least 100 records


class ConfigError(RuntimeError):
    """Raised when a required setting is missing."""


def _read_env_file(path):
    """Copy KEY=VALUE lines from a .env file into the environment.

    Real environment variables always win over the file.
    """
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


_read_env_file(ROOT / ".env")


def data_dir() -> Path:
    """Folder for everything the pipeline writes (can be moved for tests)."""
    return Path(os.getenv("ETL_DATA_DIR", ROOT / "data"))


def table_name() -> str:
    """The PostgreSQL table to use ("books", or "books_demo" in demo mode)."""
    return os.getenv("ETL_TABLE", "books")


def database_url() -> str:
    """Where PostgreSQL lives, e.g. postgresql://user:password@localhost:5432/books_etl"""
    url = os.getenv("DATABASE_URL")
    if not url:
        raise ConfigError("DATABASE_URL is not set. Copy .env.example to .env "
                          "and fill in your PostgreSQL details.")
    return url
