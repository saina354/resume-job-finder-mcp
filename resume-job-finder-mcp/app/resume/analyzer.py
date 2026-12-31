"""Rule-based extraction. It only reports text that is present in the resume."""
import re
from datetime import date

from .profile import ROLE_RULES, SOFT, TECH, education_level, find_skills

HEADINGS = {
    "education": r"(education(al qualifications?)?|academic (details|background|qualifications?)|qualifications?)",
    "experience": r"((work|professional|relevant) )?experience|employment( history)?|work history|internships?",
    "projects": r"((academic|personal|key|major) )?projects?",
    "certifications": r"(certifications?|certificates|courses( and certifications?)?|licenses?( and certifications?)?)",
    "skills": r"((technical|key|core|soft) )?skills?( summary)?|technologies",
    "other": r"(summary|profile|objective|career objective|achievements|languages|hobbies|interests|declaration|references|personal (details|information))",
}
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def split_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        head = re.sub(r"\s*&\s*", " and ", line.lower()).strip(" :-|•")
        match = next((k for k, p in HEADINGS.items() if len(head) < 45 and re.fullmatch(p, head)), None)
        if match:
            current = match
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(line)
    return sections


def experience_years(experience_text: str, whole_text: str, today: date | None = None) -> float:
    """Merge dated ranges from the experience section; fall back to an explicit 'N years' claim."""
    today = today or date.today()
    mon = r"(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?[\s,'-]*)?"
    pattern = rf"{mon}((?:19|20)\d\d)\s*(?:-|–|—|to)\s*(?:{mon}((?:19|20)\d\d)|(present|current|now|till date))"
    ranges = []
    for m in re.finditer(pattern, experience_text, re.I):
        start = int(m[2]) * 12 + MONTHS.get((m[1] or "").lower(), 1) - 1
        if m[5]:
            end = today.year * 12 + today.month - 1
        else:
            end = int(m[4]) * 12 + MONTHS.get((m[3] or "").lower(), 1) - 1
        if start <= end <= today.year * 12 + today.month - 1:
            ranges.append((start, end))
    total, last = 0, -1
    for start, end in sorted(ranges):
        start = max(start, last)
        if end > start:
            total += end - start
            last = end
    if total:
        return round(total / 12, 1)
    claim = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*years?(?:\s+of)?(?:\s+\w+){0,3}\s+experience", whole_text, re.I)
    return float(claim[1]) if claim else 0.0


def _name(header: list[str]) -> str | None:
    for line in header[:5]:
        candidate = line.split("|")[0].strip()
        if re.fullmatch(r"[^\W\d_]+(?:[ .'-]+[^\W\d_]+){0,4}\.?", candidate) and candidate.lower() not in (
            "resume", "curriculum vitae", "cv"
        ):
            return candidate
    return None


def redact(text: str) -> str:
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[email]", text)
    text = re.sub(r"(?<!\d)(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){9,11}\d(?!\d)", "[phone]", text)
    return text


def analyze(text: str) -> dict:
    sec = split_sections(text)
    join = lambda key: "\n".join(sec.get(key, []))
    skills = find_skills(text)
    years = experience_years(join("experience"), text)
    level = "fresher" if years == 0 else "entry" if years <= 2 else "mid" if years <= 5 else "senior"
    scored = sorted(((len(set(skills) & needed), role) for role, needed in ROLE_RULES.items()), reverse=True)
    roles = [role for hits, role in scored if hits >= 2][:5]
    clean = lambda key, n: [redact(x) for x in sec.get(key, [])[:n]]
    return {
        "name": _name(sec["header"]),
        "education": clean("education", 12),
        "education_level": education_level(join("education") or text),
        "technical_skills": [s for s in skills if s in TECH],
        "non_technical_skills": [s for s in skills if s in SOFT],
        "experience": clean("experience", 30),
        "experience_years": years,
        "experience_level": level,
        "projects": clean("projects", 20),
        "certifications": clean("certifications", 12),
        "suggested_roles": roles,
        "notes": [f"No '{k}' section heading detected." for k in ("education", "skills") if k not in sec],
    }
