"""Conservative verification. HTTP 200 alone is never 'verified'."""
import html
import ipaddress
import json
import re
import socket
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

import httpx

from ..integrations.base import SourceError, iso_date
from ..integrations.careers import CompanyCareers
from ..models.schemas import Job, now_iso
from .deduplication import canonical_url

CLOSED = re.compile(r"(no longer (accepting applications|available|open)|(job|position|posting|vacancy) "
                    r"(has been|is|was) (closed|filled|expired|removed)|this job has expired|applications? (are |is )?closed)", re.I)


class UnsafeURL(ValueError):
    pass


def ensure_public(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
        raise UnsafeURL("Only plain public http(s) URLs can be checked.")
    try:
        infos = socket.getaddrinfo(parts.hostname, parts.port or 443)
    except (socket.gaierror, ValueError) as exc:
        raise UnsafeURL("Host name could not be resolved.") from exc
    if any(not ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in infos):
        raise UnsafeURL("Refusing to fetch a private or local network address.")


def fetch_page(client: httpx.Client, url: str) -> tuple[int, str]:
    for _ in range(6):
        ensure_public(url)  # re-checked on every redirect
        with client.stream("GET", url, follow_redirects=False) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers.get("location", ""))
                continue
            body = b""
            for chunk in response.iter_bytes():
                body += chunk
                if len(body) > 2_000_000:
                    break
            return response.status_code, body.decode(response.encoding or "utf-8", "replace")
    raise httpx.TooManyRedirects("Too many redirects")


def _job_postings(page: str):
    for raw in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            stack = [json.loads(raw.strip())]
        except ValueError:
            continue
        while stack:
            item = stack.pop()
            if isinstance(item, list):
                stack += item
            elif isinstance(item, dict):
                if "JobPosting" in str(item.get("@type")):
                    yield item
                stack += item.get("@graph", [])


def inspect_page(status: int, page: str, title: str | None) -> tuple[str, str]:
    if status in (404, 410):
        return "expired", f"Listing page returns HTTP {status}."
    if status >= 400:
        return "unverified", f"Page could not be read (HTTP {status}); the site may block automated checks."
    norm = lambda s: re.sub(r"[^a-z0-9]", "", html.unescape(str(s)).lower())
    for posting in _job_postings(page):
        if title and norm(title) != norm(posting.get("title", "")):
            continue
        until = iso_date(posting.get("validThrough"))
        if until and datetime.fromisoformat(until) < datetime.now(timezone.utc):
            return "expired", f"Page states the posting was valid through {until[:10]}."
        if until and title:
            return "verified", f"Page has JobPosting data with this title, valid through {until[:10]}."
        return "unverified", "Page has job data but not enough to confirm it is still open."
    visible = re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", page)
    if CLOSED.search(visible):
        return "expired", "Page says the job is closed or unavailable."
    return "unverified", "Page loads, but that alone does not prove the job is open."


class Verifier:
    def __init__(self, client: httpx.Client, careers: CompanyCareers):
        self.client, self.careers = client, careers

    def _page(self, url: str, title: str | None) -> tuple[str, str]:
        try:
            return inspect_page(*fetch_page(self.client, url), title)
        except UnsafeURL as exc:
            return "unverified", str(exc)
        except httpx.HTTPError as exc:
            return "unverified", f"Could not reach the page ({type(exc).__name__})."

    def verify_job(self, job: Job) -> tuple[Job, dict]:
        checks = {}
        if job.employer_board:  # ask the employer's own feed whether it is still listed
            kind, token = job.employer_board.split(":", 1)
            try:
                live = {canonical_url(j.listing_url) for j in self.careers.fetch(kind, token)}
                if canonical_url(job.listing_url) in live:
                    status, reason = "verified", "Currently listed on the employer's own job board API."
                else:
                    status, reason = "expired", "No longer on the employer's job board."
            except SourceError as exc:
                status, reason = "unverified", f"Employer board check failed: {exc}"
        else:
            status, reason = self._page(job.listing_url, job.title)
        checks["listing_url"] = {"status": status, "reason": reason}
        if job.apply_url and job.apply_url != job.listing_url:
            a_status, a_reason = self._page(job.apply_url, job.title)
            checks["apply_url"] = {"status": a_status, "reason": a_reason}
            if a_status == "expired":
                status, reason = "expired", f"Application page: {a_reason}"
        job.verification_status, job.verification_reason, job.last_checked = status, reason, now_iso()
        return job, checks

    def verify_url(self, url: str) -> dict:
        status, reason = self._page(url, None)
        return {"url": url, "status": status, "reason": reason, "last_checked": now_iso()}
