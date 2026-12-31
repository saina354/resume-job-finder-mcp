"""Foundit has no open job-search API for individuals. Scraping it is deliberately not implemented."""
from .restricted import RestrictedPlatform


class Foundit(RestrictedPlatform):
    name, label = "foundit", "Foundit"
