import logging
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from ..integrations import RestrictedPlatform
from ..integrations.base import Connector, SourceError
from ..models.schemas import Job, SearchFilters, now_iso
from ..resume.profile import canonical_skill
from .deduplication import deduplicate
from .matching_engine import _words

log = logging.getLogger("jobfinder")

COUNTRY_CODES = {"india": "in", "usa": "us", "united states": "us", "america": "us", "uk": "gb",
                 "united kingdom": "gb", "england": "gb", "canada": "ca", "australia": "au", "germany": "de",
                 "france": "fr", "netherlands": "nl", "singapore": "sg", "uae": "ae", "united arab emirates": "ae",
                 "japan": "jp", "ireland": "ie", "new zealand": "nz", "brazil": "br", "spain": "es",
                 "italy": "it", "poland": "pl", "south africa": "za", "mexico": "mx"}
INDIAN_PLACES = ("kolkata", "bangalore", "bengaluru", "delhi", "mumbai", "hyderabad", "pune", "chennai",
                 "jharkhand", "ranchi", "jamshedpur", "dhanbad", "bokaro", "noida", "gurgaon", "gurugram",
                 "ahmedabad", "jaipur", "patna", "bhagalpur", "kochi", "indore", "chandigarh", "bihar")
SYNONYMS = {"bangalore": "bengaluru", "bengaluru": "bangalore", "gurgaon": "gurugram", "gurugram": "gurgaon"}
OPEN_REGIONS = ("worldwide", "anywhere", "global")


def normalise(f: SearchFilters) -> SearchFilters:
    f = f.model_copy()
    location = (f.location or "").lower().strip()
    if location in ("remote", "work from home", "wfh", "worldwide", "anywhere"):
        f.remote_preference, f.location = "remote", None
    elif location in COUNTRY_CODES:
        f.country, f.location = f.country or location, None
    if f.country:
        name = f.country.lower().strip()
        f.country = None if name in OPEN_REGIONS else COUNTRY_CODES.get(name, name)
    elif f.location and any(p in f.location.lower() for p in INDIAN_PLACES):
        f.country = "in"
    return f


def _location_ok(job: Job, f: SearchFilters) -> bool:
    text = job.location.lower()
    if f.location:
        city = f.location.lower().split(",")[0].strip()
        if city in text or SYNONYMS.get(city, city) in text:
            return True
        if job.work_mode != "remote" or f.remote_preference == "onsite":
            return False
    if f.country:
        names = [n for n, c in COUNTRY_CODES.items() if c == f.country]
        if job.work_mode == "remote":
            regions = [*names, *OPEN_REGIONS] + (["asia", "apac"] if f.country in ("in", "sg", "jp") else [])
            return not text or any(r in text for r in regions)
        if f.country == "in" and any(p in text for p in INDIAN_PLACES):
            return True
        # the API was already asked for this country
        return job.source.startswith(("Adzuna", "Jooble")) or "JSearch" in job.source or any(n in text for n in names)
    return True


def passes(job: Job, f: SearchFilters) -> bool:
    """Unknown values are kept (and visible as unknown); known mismatches are removed."""
    if f.job_title:
        wanted = _words(f.job_title)
        have = _words(job.title)
        key = wanted - {"developer", "engineer", "software", "jobs", "job"}
        title_ok = key <= have if key else bool(wanted & have)
        skill_ok = bool(key) and {canonical_skill(k) for k in key} <= set(job.required_skills) and bool(wanted & have)
        if not (title_ok or skill_ok):
            return False
    if f.skills and not {canonical_skill(s).lower() for s in f.skills} & {s.lower() for s in job.required_skills}:
        return False
    if f.remote_preference != "any" and job.work_mode != "unknown" and job.work_mode != f.remote_preference:
        return False
    if f.remote_preference == "remote" and job.work_mode == "unknown" and "JSearch" not in job.source:
        return False
    if not _location_ok(job, f):
        return False
    if f.experience_level and job.experience_level:
        allowed = {"fresher": {"fresher", "entry"}, "entry": {"fresher", "entry"}, "mid": {"mid"}, "senior": {"senior"}}
        if job.experience_level not in allowed[f.experience_level]:
            return False
    if f.job_type and job.job_type and job.job_type != f.job_type:
        return False
    if f.salary_min and job.salary_max and job.salary_max < f.salary_min:
        return False
    if f.salary_max and job.salary_min and job.salary_min > f.salary_max:
        return False
    if f.posted_within_days and job.posted_at:
        if datetime.fromisoformat(job.posted_at) < datetime.now(timezone.utc) - timedelta(days=f.posted_within_days):
            return False
    return True


def run_search(connectors: list[Connector], f: SearchFilters, default_query: str) -> tuple[list[Job], dict]:
    f = normalise(f)
    query = f.job_title or default_query or " ".join(f.skills[:2]) or "developer"
    if f.experience_level == "fresher" and "fresher" not in query.lower():
        api_query = f"{query} fresher"
    else:
        api_query = query
    selected = {s.lower().replace(" ", "").replace("_", "") for s in f.sources}
    report, active = {}, []
    for c in connectors:
        if selected and c.name.replace("_", "") not in selected:
            continue
        state, detail = c.status()
        if state != "ready" or isinstance(c, RestrictedPlatform):
            report[c.name] = {"status": state, "detail": detail}
        elif c.remote_only and (f.remote_preference in ("onsite", "hybrid")):
            report[c.name] = {"status": "skipped", "detail": "Remote-only board."}
        else:
            active.append(c)

    def run(c: Connector):
        try:
            found = [j for j in c.search(f, api_query) if j]
            matched = [j for j in found if passes(j, f)]
            return c.name, matched, {"status": "ok", "received": len(found), "after_filters": len(matched)}
        except SourceError as exc:
            return c.name, [], {"status": "error", "detail": str(exc)}
        except Exception as exc:  # one broken feed must not stop the others
            log.error("%s failed: %s", c.name, type(exc).__name__)
            return c.name, [], {"status": "error", "detail": f"Unexpected response ({type(exc).__name__})."}

    jobs: list[Job] = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for name, found, info in pool.map(run, active):
            jobs += found
            report[name] = info
    unique = deduplicate(jobs)
    summary = {
        "searched_at": now_iso(), "query": query, "filters": f.model_dump(exclude_defaults=True),
        "total_before_dedup": len(jobs), "duplicates_removed": len(jobs) - len(unique), "total": len(unique),
        "by_source": dict(Counter(j.source for j in unique)), "platforms": report,
    }
    return unique, summary
