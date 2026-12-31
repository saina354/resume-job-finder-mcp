from .base import Connector


class RestrictedPlatform(Connector):
    def status(self):
        via = "Listings indexed by Google can appear through JSearch" + (
            "." if self.settings.jsearch_api_key else " once JSEARCH_API_KEY is set.")
        return "restricted", f"No direct integration: access needs partner approval or login. {via}"

    def search(self, f, query):
        return []
