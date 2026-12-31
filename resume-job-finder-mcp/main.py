import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.server import create_server  # noqa: E402

if __name__ == "__main__":
    create_server().run(transport="stdio", show_banner=False)
