"""LinkedIn has no open job-search API for individuals. Scraping it is deliberately not implemented."""
from .restricted import RestrictedPlatform


class LinkedIn(RestrictedPlatform):
    name, label = "linkedin", "LinkedIn"
