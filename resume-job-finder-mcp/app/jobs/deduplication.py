import re
from urllib.parse import parse_qsl, urlencode, urlsplit

from ..models.schemas import Job


def canonical_url(url: str) -> str:
    p = urlsplit(url)
    query = urlencode([(k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith("utm_")])
    return f"{p.netloc.lower().removeprefix('www.')}{p.path.rstrip('/')}?{query}"


def _norm(value: str) -> str:
    value = re.sub(r"\b(pvt|private|ltd|limited|inc|llc|llp|gmbh)\b", "", value.lower())
    return re.sub(r"[^a-z0-9+#]", "", value)


def deduplicate(jobs: list[Job]) -> list[Job]:
    """Merge on same URL, or same company + title + city. Employer-board copies win."""
    jobs = sorted(jobs, key=lambda j: (j.employer_board is None, -len(j.description)))
    seen: dict = {}
    unique = []
    for job in jobs:
        keys = [canonical_url(job.listing_url)]
        if job.company:
            keys.append((_norm(job.company), _norm(job.title), _norm(job.location.split(",")[0])))
        kept = next((seen[k] for k in keys if k in seen), None)
        if kept:
            if canonical_url(job.listing_url) != canonical_url(kept.listing_url):
                kept.also_found_on.append({"source": job.source, "url": job.listing_url})
        else:
            unique.append(job)
            kept = job
        for k in keys:
            seen[k] = kept
    return unique
