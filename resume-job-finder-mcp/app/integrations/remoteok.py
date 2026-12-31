from .base import Connector, iso_date


class RemoteOK(Connector):
    name, label, remote_only = "remoteok", "Remote OK", True

    def status(self):
        return "ready", "Public feed of recent remote jobs. Terms require naming Remote OK and linking back."

    def search(self, f, query):
        data = self.cached_get("remoteok", 3600, "https://remoteok.com/api")
        jobs = []
        for j in data:
            if not j.get("position"):  # first element is the legal notice
                continue
            low, high = j.get("salary_min") or None, j.get("salary_max") or None
            jobs.append(self.make_job(
                title=j["position"], url=j.get("url"), company=j.get("company") or "",
                location=j.get("location") or "", description=j.get("description"), remote=True,
                salary=f"USD {low}-{high}" if low and high else None, salary_min=low, salary_max=high,
                posted_at=iso_date(j.get("date")),
            ))
        return jobs
