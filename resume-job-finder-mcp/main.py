import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.server import create_server  # noqa: E402

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    create_server().run(
        transport="http",
        host="0.0.0.0",
        port=port,
        show_banner=False,
    )