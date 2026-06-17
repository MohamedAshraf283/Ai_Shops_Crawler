"""
Shared dependency imports for the modular Product Scraper application.

The original project was a single Tkinter/Selenium script. The refactor keeps
runtime behavior stable by importing the same standard-library and third-party
names into each mixin module that owns extracted methods.
"""

import base64
import csv
import json
import os
import random
import re
import threading
import time
import traceback
from datetime import datetime
from collections import deque
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from urllib.parse import urljoin, urlparse, urlunparse, urldefrag, quote_plus, parse_qs, unquote
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
