import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import docx
import httpx
import pymupdf
import pytest

from app.config import Settings

RESUME = """Test Candidate
test.candidate@example.com | +91 90000 00000

Education
Bachelor of Computer Applications (BCA), 2025

Skills
HTML, CSS, JavaScript, React, Git, Communication

Projects
Portfolio website built with React

Certifications
Web Development Certificate
"""


@pytest.fixture
def settings(tmp_path):
    (tmp_path / "inbox").mkdir()
    return Settings(data_dir=tmp_path, allowed_dirs=[tmp_path / "inbox"])


@pytest.fixture
def pdf(settings):
    path = settings.data_dir / "inbox" / "cv.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 60), RESUME, fontsize=10)
    doc.save(path)
    doc.close()
    return path


@pytest.fixture
def docx_file(settings):
    path = settings.data_dir / "inbox" / "cv.docx"
    document = docx.Document()
    for line in RESUME.splitlines():
        document.add_paragraph(line)
    document.save(path)
    return path


def make_client(routes: dict):
    """Offline HTTP: URL substring -> (status, json or text)."""
    def handler(request):
        for part, (status, body) in routes.items():
            if part in str(request.url):
                return httpx.Response(status, text=body) if isinstance(body, str) else httpx.Response(status, json=body)
        return httpx.Response(503)
    return httpx.Client(transport=httpx.MockTransport(handler))
