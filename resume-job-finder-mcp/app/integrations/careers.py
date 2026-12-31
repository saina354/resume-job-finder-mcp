"""Employer career boards through the public Greenhouse, Lever and Ashby job-board APIs."""
import re

from .base import Connector, SourceError, iso_date, job_type_of

ENDPOINTS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}",
}


class CompanyCareers(Connector):
    name, label = "company_careers", "Company career site"

    def boards(self) -> list[tuple[str, str]]:
        s = self.settings
        pairs = [("greenhouse", t) for t in s.greenhouse_boards]
        pairs += [("lever", t) for t in s.lever_companies] + [("ashby", t) for t in s.ashby_boards]
        return [(kind, token) for kind, token in pairs if re.fullmatch(r"[A-Za-z0-9._-]+", token)]

    def status(self):
        if self.boards():
            return "ready", f"{len(self.boards())} employer board(s) configured."
        return "needs_configuration", "Add company tokens to GREENHOUSE_BOARDS, LEVER_COMPANIES or ASHBY_BOARDS."

    def fetch(self, kind: str, token: str) -> list:
        data = self.request("GET", ENDPOINTS[kind].format(token))
        rows = data if kind == "lever" else data.get("jobs", [])
        company = token.replace("-", " ").title()
        jobs = []
        for j in rows:
            common = {"company": company, "employer_board": f"{kind}:{token}",
                      "source": f"{company} careers ({kind.title()})"}
            if kind == "greenhouse":
                job = self.make_job(title=j.get("title"), url=j.get("absolute_url"), description=j.get("content"),
                                    location=(j.get("location") or {}).get("name"),
                                    posted_at=iso_date(j.get("first_published")), **common)
            elif kind == "lever":
                cats = j.get("categories") or {}
                lists = " ".join(f"{x.get('text', '')} {x.get('content', '')}" for x in j.get("lists") or [])
                job = self.make_job(title=j.get("text"), url=j.get("hostedUrl"), apply_url=j.get("applyUrl"),
                                    description=f"{j.get('descriptionPlain', '')}\n{lists}",
                                    location=cats.get("location"), job_type=job_type_of(cats.get("commitment")),
                                    remote=j.get("workplaceType") == "remote",
                                    posted_at=iso_date(j.get("createdAt")), **common)
            else:
                if j.get("isListed") is False:
                    continue
                job = self.make_job(title=j.get("title"), url=j.get("jobUrl"), apply_url=j.get("applyUrl"),
                                    description=j.get("descriptionPlain"), location=j.get("location"),
                                    remote=j.get("isRemote"), job_type=job_type_of(j.get("employmentType")),
                                    posted_at=iso_date(j.get("publishedAt")), **common)
            if job:
                jobs.append(job)
        return jobs

    def search(self, f, query):
        jobs, failures = [], []
        for kind, token in self.boards():
            try:
                jobs += self.fetch(kind, token)
            except SourceError as exc:
                failures.append(f"{kind}:{token}: {exc}")
        if failures and not jobs:
            raise SourceError("; ".join(failures))
        return jobs
