"""Offline tests. All jobs below are test fixtures on example.com, never shown to users."""
import asyncio
import json

import pytest
from fastmcp import Client

from app.integrations import CONNECTORS, Adzuna, Jooble, JSearch, Remotive
from app.integrations.base import SourceError
from app.jobs import verification
from app.jobs.deduplication import deduplicate
from app.jobs.matching_engine import match
from app.jobs.search_engine import normalise, run_search
from app.models.schemas import Job, SearchFilters
from app.resume.analyzer import analyze, experience_years
from app.resume.parser import ResumeError, extract_text
from app.server import create_server
from app.storage.job_storage import JobStorage
from app.storage.resume_storage import ResumeStorage
from conftest import RESUME, make_client

FEED = {"jobs": [{"title": "Frontend Developer", "url": "https://example.com/job/1", "company_name": "Fixture Co",
                  "candidate_required_location": "Worldwide", "job_type": "full_time",
                  "description": "<p>React, JavaScript, CSS and Next.js</p>", "publication_date": "2026-12-20T00:00:00"}]}
TOOLS = {"upload_resume", "analyze_resume", "update_candidate_preferences", "search_jobs", "match_jobs",
         "get_job_details", "verify_job_link", "get_supported_platforms", "get_job_search_summary",
         "clear_or_replace_resume"}


def job(**kw):
    base = dict(id="a" * 12, title="Frontend Developer", company="Fixture Co", source="x",
                listing_url="https://example.com/a")
    return Job(**{**base, **kw})


def test_pdf_and_docx_parsing(pdf, docx_file):
    for path in (pdf, docx_file):
        assert "React" in extract_text(path)


def test_resume_security(settings, tmp_path):
    store = ResumeStorage(settings)
    outside = tmp_path / "secret.pdf"
    outside.write_bytes(b"%PDF-1.4")
    fake = settings.data_dir / "inbox" / "fake.pdf"
    fake.write_text("not a pdf")
    for bad in (str(outside), "../secret.pdf", "fake.pdf", "missing.pdf"):
        with pytest.raises(ResumeError):
            store.resolve_source(bad)


def test_analysis_does_not_invent():
    p = analyze(RESUME)
    assert p["name"] == "Test Candidate" and p["experience_level"] == "fresher" and p["experience_years"] == 0
    assert "React" in p["technical_skills"] and "Node.js" not in p["technical_skills"]
    assert "Frontend Developer" in p["suggested_roles"] and p["education_level"] == 2


def test_experience_ranges_merge():
    assert experience_years("Jan 2020 - Jan 2022\nJan 2021 - Jan 2023", "") == 3.0


def test_search_and_filters(settings):
    c = Remotive(settings, JobStorage(settings), make_client({"remotive": (200, FEED)}))
    jobs, summary = run_search([c], SearchFilters(job_title="Front End Developer", country="India",
                                                  remote_preference="remote"), "")
    assert [j.title for j in jobs] == ["Frontend Developer"] and summary["total"] == 1
    assert not run_search([c], SearchFilters(job_title="Backend Developer"), "")[0]


def test_location_normalising():
    assert normalise(SearchFilters(location="Bokaro")).country == "in"
    assert normalise(SearchFilters(location="work from home")).remote_preference == "remote"


def test_matching_is_transparent():
    person = analyze(RESUME)
    result = match(job(required_skills=["React", "JavaScript", "Next.js"]), person, {})
    assert result["matching_skills"] == ["React", "JavaScript"] and result["missing_skills"] == ["Next.js"]
    assert result["match_score"] < 100
    assert match(job(), person, {})["match_score"] <= 50  # no skills listed


def test_duplicates():
    a = job(source="one")
    b = job(source="two", listing_url="https://example.com/a?utm_source=x")
    c = job(source="three", listing_url="https://other.example.com/z")
    merged = deduplicate([a, b, c])
    assert len(merged) == 1 and merged[0].also_found_on


def test_page_verification():
    ld = {"@type": "JobPosting", "title": "Frontend Developer", "validThrough": "2099-01-01"}
    page = f'<script type="application/ld+json">{json.dumps(ld)}</script>'
    assert verification.inspect_page(200, page, "Frontend Developer")[0] == "verified"
    assert verification.inspect_page(200, page.replace("2099", "2020"), "Frontend Developer")[0] == "expired"
    assert verification.inspect_page(200, "<p>Welcome</p>", "Frontend Developer")[0] == "unverified"
    assert verification.inspect_page(200, "<p>This job has expired</p>", None)[0] == "expired"
    assert verification.inspect_page(404, "", None)[0] == "expired"
    assert verification.inspect_page(403, "", None)[0] == "unverified"


@pytest.mark.parametrize("url", ["http://127.0.0.1/", "http://169.254.169.254/", "file:///etc/passwd"])
def test_private_urls_refused(url):
    with pytest.raises(verification.UnsafeURL):
        verification.ensure_public(url)


def test_api_errors_and_missing_keys(settings):
    store = JobStorage(settings)
    for cls in (Adzuna, Jooble, JSearch):
        assert cls(settings, store, make_client({})).status()[0] == "needs_credentials"
    settings.jsearch_api_key = "secret-key"
    with pytest.raises(SourceError) as err:
        JSearch(settings, store, make_client({"jsearch": (403, {})})).search(SearchFilters(), "developer")
    assert "secret-key" not in str(err.value)
    jobs, summary = run_search([Remotive(settings, store, make_client({}))], SearchFilters(), "developer")
    assert jobs == [] and summary["platforms"]["remotive"]["status"] == "error"


def test_keyed_connectors_parse(settings):
    store = JobStorage(settings)
    settings.adzuna_app_id = settings.adzuna_app_key = settings.jooble_api_key = settings.jsearch_api_key = "k"
    link = "https://example.com/j"
    cases = [(Adzuna, {"results": [{"title": "Dev", "redirect_url": link}]}),
             (Jooble, {"jobs": [{"title": "Dev", "link": link}]}),
             (JSearch, {"data": {"jobs": [{"job_title": "Dev", "job_apply_link": link, "job_publisher": "LinkedIn"}]}})]
    for cls, body in cases:
        found = cls(settings, store, make_client({"": (200, body)})).search(SearchFilters(), "dev")
        assert found[0].listing_url == link


def test_listing_without_link_is_dropped(settings):
    c = Remotive(settings, JobStorage(settings), make_client({}))
    assert c.make_job(title="Dev", url="") is None
    assert len(CONNECTORS) == 11


def test_mcp_tools_end_to_end(settings, pdf, monkeypatch):
    monkeypatch.setattr(verification, "ensure_public", lambda url: None)
    server = create_server(settings, make_client({"remotive": (200, FEED), "example.com": (200, "<p>Job</p>")}))

    async def scenario():
        async with Client(server) as client:
            assert {t.name for t in await client.list_tools()} == TOOLS

            async def call(name, **args):
                return (await client.call_tool(name, args)).structured_content

            assert (await call("upload_resume", file_path="cv.pdf"))["ok"]
            assert (await call("analyze_resume", include_text=True))["resume_text"].count("[email]") == 1
            assert (await call("update_candidate_preferences", roles=["Frontend Developer"]))["ok"]
            found = await call("search_jobs", filters={"job_title": "Frontend Developer", "sources": ["remotive"]})
            job_id = found["jobs"][0]["id"]
            matched = await call("match_jobs")
            assert matched["jobs"][0]["verification_status"] == "unverified"
            assert (await call("get_job_details", job_id=job_id))["ok"]
            assert (await call("verify_job_link", job_id=job_id))["ok"]
            assert not (await call("verify_job_link"))["ok"]
            assert (await call("get_supported_platforms"))["ok"]
            assert (await call("get_job_search_summary"))["top_matches"]
            assert (await call("clear_or_replace_resume"))["ok"]
            assert not (await call("match_jobs"))["ok"]

    asyncio.run(scenario())


def test_expired_listings_are_removed(settings, pdf, monkeypatch):
    monkeypatch.setattr(verification, "ensure_public", lambda url: None)
    server = create_server(settings, make_client({"remotive": (200, FEED), "example.com": (404, "")}))
    c = Remotive(settings, JobStorage(settings), make_client({}))
    assert c.make_job(title="Dev", url="https://example.com/x", expires_at="2020-01-01T00:00:00Z") is None

    async def scenario():
        async with Client(server) as client:
            async def call(name, **args):
                return (await client.call_tool(name, args)).structured_content

            await call("upload_resume", file_path="cv.pdf")
            only = {"sources": ["remotive"]}
            matched = await call("match_jobs", filters=only)
            assert matched["jobs"] == [] and matched["expired_removed"] == 1
            again = await call("search_jobs", filters=only)
            assert again["jobs"] == [] and again["summary"]["expired_removed"] == 1

    asyncio.run(scenario())
