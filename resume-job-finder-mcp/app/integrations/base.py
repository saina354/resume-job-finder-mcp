"""Common connector behaviour. A connector returns only what the platform sent."""
import hashlib
import html
import re
from datetime import datetime, timezone

import httpx

from ..config import Settings
from ..models.schemas import Job, SearchFilters
from ..resume.profile import find_skills
from ..storage.job_storage import JobStorage

USER_AGENT = "resume-job-finder-mcp/1.0 (personal job search)"


class SourceError(Exception):
    """Message is safe to show: it never contains URLs or keys."""


def strip_html(value: str | None) -> str:
    value = html.unescape(value or "")
    value = re.sub(r"(?i)<(br|/p|/li|/h\d|/div)[^>]*>", "\n", value)
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"[ \t\xa0]+", " ", re.sub(r"\n\s*\n+", "\n", value)).strip()


def iso_date(value) -> str | None:
    if value in (None, "", 0):
        return None
    try:
        if isinstance(value, (int, float)):
            seconds = value / 1000 if value > 1e11 else value
            return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="seconds")
        text = re.sub(r"(\.\d{6})\d+", r"\1", str(value).replace("Z", "+00:00"))
        parsed = datetime.fromisoformat(text)
        return (parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)).isoformat(timespec="seconds")
    except (ValueError, OverflowError, OSError):
        return None


def years_required(text: str) -> float | None:
    m = re.search(r"(\d{1,2})\s*(?:\+|(?:-|–|to)\s*\d{1,2})?\s*(?:years?|yrs?)(?:\s+of)?(?:\s+[\w/.-]+){0,4}?\s+experience", text, re.I)
    m = m or re.search(r"experience\s*(?:required)?\s*[:\-]?\s*(\d{1,2})\s*(?:\+|(?:-|–|to)\s*\d{1,2})?\s*(?:years?|yrs?)", text, re.I)
    return float(m[1]) if m else None


def level_of(title: str, description: str, years: float | None) -> str | None:
    if re.search(r"\b(senior|sr\.?|lead|principal|staff|head|architect|manager)\b", title, re.I):
        return "senior"
    if re.search(r"\b(intern|internship|trainee|fresher|graduate|apprentice)\b", title, re.I):
        return "fresher"
    if years is not None:
        return "fresher" if years == 0 else "entry" if years <= 2 else "mid" if years <= 5 else "senior"
    if re.search(r"\b(junior|jr\.?|entry[- ]level|associate)\b", title, re.I):
        return "entry"
    if re.search(r"\bfreshers? (can|may|are|welcome)|\bentry[- ]level\b", description, re.I):
        return "entry"
    return None


def mode_of(text: str, remote_flag: bool | None = None) -> str:
    if re.search(r"\bhybrid\b", text, re.I):
        return "hybrid"
    if remote_flag or re.search(r"\b(remote|work from home|wfh)\b", text, re.I):
        return "remote"
    if re.search(r"\b(on-?site|work from office|in[- ]office)\b", text, re.I):
        return "onsite"
    return "unknown"


def job_type_of(value) -> str | None:
    text = " ".join(value) if isinstance(value, list) else str(value or "")
    text = text.lower().replace("_", "-").replace(" ", "-")
    for key, label in (("intern", "internship"), ("part", "part-time"), ("contract", "contract"),
                       ("freelance", "contract"), ("full", "full-time")):
        if key in text:
            return label
    return None


class Connector:
    name = ""
    label = ""
    remote_only = False

    def __init__(self, settings: Settings, storage: JobStorage, client: httpx.Client):
        self.settings, self.storage, self.client = settings, storage, client

    def status(self) -> tuple[str, str]:
        return "ready", "Public API, no key needed."

    def search(self, f: SearchFilters, query: str) -> list[Job]:
        raise NotImplementedError

    def request(self, method: str, url: str, **kwargs):
        try:
            response = self.client.request(method, url, **kwargs)
        except httpx.TimeoutException as exc:
            raise SourceError("Request timed out.") from exc
        except httpx.HTTPError as exc:
            raise SourceError(f"Network error ({type(exc).__name__}).") from exc
        if response.status_code in (401, 403):
            raise SourceError(f"Access refused (HTTP {response.status_code}). Check the API key or plan.")
        if response.status_code == 429:
            raise SourceError("Rate limit reached. Try again later.")
        if response.status_code >= 400:
            raise SourceError(f"Platform returned HTTP {response.status_code}.")
        try:
            return response.json()
        except ValueError as exc:
            raise SourceError("Platform returned an unreadable response.") from exc

    def cached_get(self, key: str, ttl: int, url: str, **kwargs):
        data = self.storage.cache_get(key, ttl)
        if data is None:
            data = self.request("GET", url, **kwargs)
            self.storage.cache_set(key, data)
        return data

    def make_job(self, *, title, url, description="", remote=None, **extra) -> Job | None:
        """Listings without a title or a real http(s) link are dropped."""
        if not title or not str(url or "").startswith(("http://", "https://")):
            return None
        expires = iso_date(extra.pop("expires_at", None))
        if expires and datetime.fromisoformat(expires) < datetime.now(timezone.utc):
            return None  # the source itself says the listing has ended
        title, description = strip_html(title), strip_html(description)
        location = strip_html(extra.pop("location", "") or "")
        years = years_required(description)
        extra.setdefault("apply_url", url)
        extra.setdefault("source", self.label)
        return Job(
            id=hashlib.sha256(url.encode()).hexdigest()[:12],
            title=title, listing_url=url, location=location, description=description[:6000],
            work_mode=mode_of(f"{title} {location}", remote),
            min_years=years, experience_level=level_of(title, description, years),
            required_skills=find_skills(f"{title}\n{description}"), **extra,
        )
