"""Naukri has no open job-search API for individuals. Scraping it is deliberately not implemented."""
from .restricted import RestrictedPlatform


class Naukri(RestrictedPlatform):
    name, label = "naukri", "Naukri"
