"""Settings loaded from .env. Paths are absolute because Claude Desktop starts the server elsewhere."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


def _list(name: str) -> list[str]:
    return [p.strip() for p in os.getenv(name, "").split(",") if p.strip()]


@dataclass
class Settings:
    data_dir: Path
    allowed_dirs: list[Path]
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    jooble_api_key: str = ""
    jooble_base_url: str = "https://in.jooble.org/api"
    jsearch_api_key: str = ""
    greenhouse_boards: list[str] = field(default_factory=list)
    lever_companies: list[str] = field(default_factory=list)
    ashby_boards: list[str] = field(default_factory=list)
    timeout: float = 20.0
    max_resume_bytes: int = 10 * 1024 * 1024


def load_settings() -> Settings:
    load_dotenv(ROOT / ".env")
    data = Path(os.getenv("JOBFINDER_DATA_DIR") or ROOT / "data").expanduser().resolve()
    extra = [Path(p).expanduser().resolve() for p in _list("RESUME_ALLOWED_DIRS")]
    return Settings(
        data_dir=data,
        allowed_dirs=[data / "inbox", *extra],
        adzuna_app_id=os.getenv("ADZUNA_APP_ID", "").strip(),
        adzuna_app_key=os.getenv("ADZUNA_APP_KEY", "").strip(),
        jooble_api_key=os.getenv("JOOBLE_API_KEY", "").strip(),
        jooble_base_url=(os.getenv("JOOBLE_BASE_URL") or "https://in.jooble.org/api").rstrip("/"),
        jsearch_api_key=os.getenv("JSEARCH_API_KEY", "").strip(),
        greenhouse_boards=_list("GREENHOUSE_BOARDS"),
        lever_companies=_list("LEVER_COMPANIES"),
        ashby_boards=_list("ASHBY_BOARDS"),
    )
