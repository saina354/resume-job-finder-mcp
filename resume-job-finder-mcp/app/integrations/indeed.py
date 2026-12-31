"""Indeed has no open job-search API for individuals. Scraping it is deliberately not implemented."""
from .restricted import RestrictedPlatform


class Indeed(RestrictedPlatform):
    name, label = "indeed", "Indeed"
