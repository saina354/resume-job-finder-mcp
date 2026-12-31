from .base import Connector, job_type_of


class Remotive(Connector):
    name, label, remote_only = "remotive", "Remotive", True

    def status(self):
        return "ready", "Public API. Listings are delayed 24h; results cached 6h to respect limits."

    def search(self, f, query):
        data = self.cached_get("remotive", 6 * 3600, "https://remotive.com/api/remote-jobs")
        return [self.make_job(
            title=j.get("title"), url=j.get("url"), company=j.get("company_name") or "",
            location=j.get("candidate_required_location") or "", description=j.get("description"),
            remote=True, salary=j.get("salary") or None, job_type=job_type_of(j.get("job_type")),
            posted_at=j.get("publication_date"),
        ) for j in data.get("jobs", [])]
