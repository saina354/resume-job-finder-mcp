from .base import Connector, iso_date, job_type_of


class Arbeitnow(Connector):
    name, label = "arbeitnow", "Arbeitnow"

    def status(self):
        return "ready", "Public API. Mainly Germany/Europe jobs."

    def search(self, f, query):
        jobs = []
        for page in (1, 2):
            data = self.cached_get(f"arbeitnow-{page}", 3600,
                                   f"https://www.arbeitnow.com/api/job-board-api?page={page}")
            jobs += [self.make_job(
                title=j.get("title"), url=j.get("url"), company=j.get("company_name") or "",
                location=j.get("location") or "", description=j.get("description"),
                remote=j.get("remote"), job_type=job_type_of(j.get("job_types")),
                posted_at=iso_date(j.get("created_at")),
            ) for j in data.get("data", [])]
        return jobs
