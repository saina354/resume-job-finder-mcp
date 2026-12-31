from .base import Connector, iso_date, job_type_of


class Jooble(Connector):
    name, label = "jooble", "Jooble"

    def status(self):
        if self.settings.jooble_api_key:
            return "ready", "API key set. Keys are issued per country site (JOOBLE_BASE_URL)."
        return "needs_credentials", "Set JOOBLE_API_KEY (request at in.jooble.org/api/about for India)."

    def search(self, f, query):
        place = f.location or ("India" if f.country in (None, "in") else f.country.upper())
        if f.remote_preference == "remote":
            query = f"{query} remote"
        data = self.request("POST", f"{self.settings.jooble_base_url}/{self.settings.jooble_api_key}",
                            json={"keywords": query, "location": place, "page": "1"})
        return [self.make_job(
            title=j.get("title"), url=j.get("link"), company=j.get("company") or "",
            location=j.get("location") or "", description=j.get("snippet"), publisher=j.get("source") or None,
            salary=j.get("salary") or None, job_type=job_type_of(j.get("type")),
            posted_at=iso_date(j.get("updated")),
        ) for j in data.get("jobs", [])]
