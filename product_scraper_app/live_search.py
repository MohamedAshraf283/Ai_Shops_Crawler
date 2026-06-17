"""
Live Web Searcher workflow mixin for query generation, browser harvesting, validation, and session storage.

This module was extracted from the original monolithic ProductScraperApp class.
It intentionally keeps method names and behavior stable so the public GUI flow
remains compatible while the codebase becomes easier to maintain and test.
"""

from .dependencies import *


class LiveSearchMixin:
    """
    Live Web Searcher workflow mixin for query generation, browser harvesting, validation, and session storage.

    The mixin expects to be combined by :class:`product_scraper_app.app.ProductScraperApp`,
    which provides shared Tkinter variables, runtime flags, and cross-mixin methods.
    """

