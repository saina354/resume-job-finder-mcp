from pathlib import Path

import docx
import pymupdf


class ResumeError(ValueError):
    pass


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    try:
        if suffix == ".pdf":
            with pymupdf.open(path) as pdf:
                if pdf.needs_pass:
                    raise ResumeError("The PDF is password protected. Upload an unlocked copy.")
                text = "\n".join(page.get_text("text") for page in pdf)
        elif suffix == ".docx":
            document = docx.Document(str(path))
            parts = [p.text for p in document.paragraphs]
            for table in document.tables:
                for row in table.rows:
                    cells = dict.fromkeys(c.text.strip() for c in row.cells)  # merged cells repeat
                    parts.append(" | ".join(c for c in cells if c))
            for section in document.sections:
                parts[:0] = [p.text for p in section.header.paragraphs]
            text = "\n".join(parts)
        else:
            raise ResumeError("Only .pdf and .docx resumes are supported.")
    except ResumeError:
        raise
    except Exception as exc:
        raise ResumeError(f"Could not read this {suffix} file. It may be damaged.") from exc
    if len(text.strip()) < 50:
        raise ResumeError("Almost no text found. Scanned image resumes are not supported; export a text PDF.")
    return text
