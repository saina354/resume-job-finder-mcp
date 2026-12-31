import json
import shutil
from pathlib import Path

from ..config import Settings
from ..resume.parser import ResumeError, extract_text


class ResumeStorage:
    def __init__(self, settings: Settings):
        self.s = settings
        self.dir = settings.data_dir / "resume"
        self.dir.mkdir(parents=True, exist_ok=True)
        (settings.data_dir / "inbox").mkdir(parents=True, exist_ok=True)
        self.profile_file = self.dir / "profile.json"
        self.prefs_file = settings.data_dir / "preferences.json"

    def resolve_source(self, file_path: str) -> Path:
        path = Path(file_path.strip().strip('"')).expanduser()
        if not path.is_absolute():
            path = self.s.data_dir / "inbox" / path
        path = path.resolve()  # follows symlinks and '..' before the containment check
        if not any(path.is_relative_to(d) for d in self.s.allowed_dirs):
            raise ResumeError(f"For safety, put the resume in {self.s.data_dir / 'inbox'} "
                              "(or add its folder to RESUME_ALLOWED_DIRS).")
        if path.suffix.lower() not in (".pdf", ".docx"):
            raise ResumeError("Only .pdf and .docx resumes are supported.")
        if not path.is_file():
            raise ResumeError(f"File not found: {path.name}")
        if path.stat().st_size > self.s.max_resume_bytes:
            raise ResumeError("File is larger than 10 MB.")
        with path.open("rb") as fh:
            magic = fh.read(4)
        if magic != (b"%PDF" if path.suffix.lower() == ".pdf" else b"PK\x03\x04"):
            raise ResumeError("File content does not match its extension.")
        return path

    def save(self, file_path: str) -> str:
        source = self.resolve_source(file_path)
        text = extract_text(source)  # validate before replacing the old resume
        self.clear()
        shutil.copyfile(source, self.dir / f"resume{source.suffix.lower()}")
        return text

    def text(self) -> str:
        for name in ("resume.pdf", "resume.docx"):
            if (self.dir / name).exists():
                return extract_text(self.dir / name)
        raise ResumeError("No resume stored. Call upload_resume first.")

    def clear(self) -> int:
        removed = 0
        for item in self.dir.iterdir():
            item.unlink()
            removed += 1
        return removed

    def save_json(self, path: Path, data: dict) -> None:
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def load_json(self, path: Path) -> dict:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
