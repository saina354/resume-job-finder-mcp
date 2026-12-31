"""JSearch (OpenWeb Ninja): a licensed third-party API over Google for Jobs.
This is how LinkedIn, Indeed, Naukri and Foundit postings can appear, when Google indexes them."""
from .base import Connector, iso_date, job_type_of

TYPES = {"full-time": "FULLTIME", "part-time": "PARTTIME", "internship": "INTERN", "contract": "CONTRACTOR"}


class JSearch(Connector):
    name, label = "jsearch", "Google for Jobs (JSearch)"

    def status(self):
        if self.settings.jsearch_api_key:
            return "ready", "API key set (not validated until a search runs)."
        return "needs_credentials", "Set JSEARCH_API_KEY (openwebninja.com, has a free tier)."

    def search(self, f, query):
        text = query
        if f.location:
            text += f" in {f.location}"
        params = {"query": text, "country": f.country or "in", "num_pages": 1}
        if f.remote_preference == "remote":
            params["work_from_home"] = "true"
        if f.job_type:
            params["employment_types"] = TYPES[f.job_type]
        data = self.request("GET", "https://api.openwebninja.com/jsearch/search-v2", params=params,
                            headers={"x-api-key": self.settings.jsearch_api_key}).get("data") or {}
        rows = data.get("jobs", []) if isinstance(data, dict) else data
        jobs = []
        for j in rows:
            options = j.get("apply_options") or []
            direct = next((o["apply_link"] for o in options if o.get("is_direct") and o.get("apply_link")), None)
            url = j.get("job_apply_link") or direct
            publisher = j.get("job_publisher") or None
            low, high = j.get("job_min_salary"), j.get("job_max_salary")
            period = j.get("job_salary_period")
            annual = str(period or "").upper() == "YEAR"
            jobs.append(self.make_job(
                title=j.get("job_title"), url=url, company=j.get("employer_name") or "",
                apply_url=direct or url, publisher=publisher,
                source=f"{publisher} via JSearch" if publisher else self.label,
                location=", ".join(x for x in (j.get("job_city"), j.get("job_state"), j.get("job_country")) if x),
                description=j.get("job_description"), remote=j.get("job_is_remote"),
                job_type=job_type_of(j.get("job_employment_type")),
                salary=f"{low}-{high} per {period or 'unknown period'}" if low and high else None,
                salary_min=low if annual else None, salary_max=high if annual else None,
                posted_at=iso_date(j.get("job_posted_at_datetime_utc")),
                expires_at=j.get("job_offer_expiration_datetime_utc"),
                also_found_on=[{"source": o.get("publisher"), "url": o.get("apply_link")}
                               for o in options if o.get("apply_link") not in (None, url)],
            ))
        return jobs
