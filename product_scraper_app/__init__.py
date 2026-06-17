"""
Modular Product Scraper application package.

Exports:
    ProductScraperApp: The main Tkinter application class.
    run_app: Convenience entry point for launching the desktop application.
"""

from .app import ProductScraperApp, run_app

__all__ = ["ProductScraperApp", "run_app"]
