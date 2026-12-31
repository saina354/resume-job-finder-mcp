from .base import Connector, SourceError, iso_date, job_type_of

COUNTRIES = {"at", "au", "be", "br", "ca", "ch", "de", "es", "fr", "gb", "in", "it", "mx", "nl", "nz", "pl", "sg", "us", "za"}


class Adzuna(Connector):
    name, label = "adzuna", "Adzuna"

    def status(self):
        if self.settings.adzuna_app_id and self.settings.adzuna_app_key:
            return "ready", "API keys set (not validated until a search runs)."
        return "needs_credentials", "Set ADZUNA_APP_ID and ADZUNA_APP_KEY (developer.adzuna.com)."

    def search(self, f, query):
        country = f.country or "in"
        if country not in COUNTRIES:
            raise SourceError(f"Adzuna does not cover country code '{country}'.")
        params = {"app_id": self.settings.adzuna_app_id, "app_key": self.settings.adzuna_app_key,
                  "results_per_page": 50, "what": query}
        if f.location:
            params["where"] = f.location
        if f.posted_within_days:
            params["max_days_old"] = f.posted_within_days
        if f.remote_preference == "remote":
            params["what"] = f"{query} remote"
        data = self.request("GET", f"https://api.adzuna.com/v1/api/jobs/{country}/search/1", params=params)
        jobs = []
        for j in data.get("results", []):
            predicted = str(j.get("salary_is_predicted", "0")) == "1"
            low, high = (None, None) if predicted else (j.get("salary_min"), j.get("salary_max"))
            jobs.append(self.make_job(
                title=j.get("title"), url=j.get("redirect_url"),
                company=(j.get("company") or {}).get("display_name") or "",
                location=(j.get("location") or {}).get("display_name") or "",
                description=j.get("description"),
                job_type=job_type_of(j.get("contract_time")) or job_type_of(j.get("contract_type")),
                salary=f"{low:.0f}-{high:.0f} (annual, local currency)" if low and high else None,
                salary_min=low, salary_max=high, posted_at=iso_date(j.get("created")),
            ))
        return jobs
