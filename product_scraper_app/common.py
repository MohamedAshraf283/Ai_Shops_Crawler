"""
Shared runtime utilities for logging, driver creation, URL normalization, stop handling, and partial saves.

This module was extracted from the original monolithic ProductScraperApp class.
It intentionally keeps method names and behavior stable so the public GUI flow
remains compatible while the codebase becomes easier to maintain and test.
"""

from .dependencies import *


class CommonMixin:
    """
    Shared runtime utilities for logging, driver creation, URL normalization, stop handling, and partial saves.

    The mixin expects to be combined by :class:`product_scraper_app.app.ProductScraperApp`,
    which provides shared Tkinter variables, runtime flags, and cross-mixin methods.
    """


    def choose_folder(self):
        """Open a folder picker and store the selected output folder."""
        folder = filedialog.askdirectory()
        if folder:
            self.output_folder.set(folder)

    def log(self, message, level="INFO", step=None, url=None):
        """
        سجل تفصيلي سريع وآمن للـ threads.
        يتم تجميع الرسائل في buffer وعرضها على دفعات لتقليل تهنيج الواجهة أثناء الزحف.
        """
        timestamp = datetime.now().strftime("%H:%M:%S")
        prefix = f"[{timestamp}] [{level}]"
        if step:
            prefix += f" [{step}]"
        if url:
            prefix += f" URL={url}"
        self._log_buffer.append(f"{prefix} {message}")

        if not self._log_flush_scheduled:
            self._log_flush_scheduled = True
            self.root.after(120, self.flush_logs)

    def flush_logs(self):
        """Flush buffered log messages into the shared Tkinter log widget safely."""
        try:
            if self._log_buffer:
                chunk = "\n".join(self._log_buffer) + "\n"
                self._log_buffer.clear()
                self.log_box.insert(tk.END, chunk)
                self.log_box.see(tk.END)
        finally:
            self._log_flush_scheduled = False
            if self._log_buffer:
                self._log_flush_scheduled = True
                self.root.after(120, self.flush_logs)

    def log_exception(self, title, exc, url=None):
        """Log an exception message and traceback using the shared log system."""
        self.log(f"{title}: {exc}", level="ERROR", url=url)
        self.log(traceback.format_exc(), level="DEBUG")

    def set_running_state(self, running):
        """Update start, stop, pause, resume, and end button states without mixing mode-specific controls."""
        def update():
            self.start_button.config(state="disabled" if running else "normal")
            self.start_links_button.config(state="disabled" if running else "normal")
            self.stop_button.config(state="normal" if running else "disabled")
            if hasattr(self, "force_stop_button"):
                self.force_stop_button.config(state="normal" if running else "disabled")
        self.root.after(0, update)

    def request_stop(self):
        """Request a safe stop that finishes the current unit of work and then saves completed data."""
        self.stop_requested = True
        self.log("تم طلب الإيقاف الآمن. سيتم التوقف بعد انتهاء الصفحة الحالية ثم حفظ النتائج المكتملة.", level="STOP", step="SAFE_STOP")

    def request_force_stop(self):
        """
        إيقاف فوري قدر الإمكان:
        - يضع علامات الإيقاف.
        - يغلق المتصفح من Thread منفصل لكسر أي driver.get أو انتظار حالي.
        - يحفظ آخر نتائج مكتملة فقط، ولا يحفظ الصفحة الحالية إن لم يكتمل استخراجها.
        """
        self.stop_requested = True
        self.force_stop_requested = True
        self.log("تم طلب الإيقاف الإجباري. سيتم إغلاق المتصفح وحفظ آخر نتائج مكتملة فقط.", level="FORCE", step="FORCE_STOP")

        driver = self.current_driver
        if driver:
            def close_driver_now():
                try:
                    driver.quit()
                except Exception:
                    pass
            threading.Thread(target=close_driver_now, daemon=True).start()

        self.save_last_completed_work(reason="force_stop")

    def sleep_interruptible(self, seconds, step=0.1):
        """Sleep in short intervals so stop and force-stop requests can interrupt long waits."""
        end_time = time.time() + max(0, seconds)
        while time.time() < end_time:
            if self.stop_requested or self.force_stop_requested:
                return False
            time.sleep(min(step, end_time - time.time()))
        return True

    def save_last_completed_work(self, reason="partial"):
        """حفظ آخر بيانات مكتملة فقط."""
        try:
            if self.last_link_results and self.last_link_filename and self.last_link_folder:
                rows = self.unique_link_rows(self.last_link_results)
                safe_name = f"{self.last_link_filename}_{reason}_saved"
                self.log(f"حفظ جزئي للروابط المكتملة: {len(rows)} رابط.", level="SAVE", step="PARTIAL_LINKS")
                if self.save_links_csv.get():
                    self.save_links_to_csv(rows, safe_name, self.last_link_folder)
                if self.save_links_txt.get():
                    self.save_links_to_txt(rows, safe_name, self.last_link_folder)
                if self.save_links_json.get() and self.last_link_tree:
                    self.save_tree_to_json(self.last_link_tree, safe_name, self.last_link_folder)
                    self.save_classified_links_to_json(rows, safe_name, self.last_link_folder)

            if self.last_product_results and self.last_product_filename and self.last_product_folder:
                safe_name = f"{self.last_product_filename}_{reason}_saved"
                self.log(f"حفظ جزئي للمنتجات المكتملة: {len(self.last_product_results)} منتج.", level="SAVE", step="PARTIAL_PRODUCTS")
                if self.save_csv.get():
                    self.save_products_to_csv(self.last_product_results, safe_name, self.last_product_folder)
                if self.save_txt.get():
                    self.save_products_to_txt(self.last_product_results, safe_name, self.last_product_folder)
        except Exception as e:
            self.log_exception("تعذر الحفظ الجزئي", e)

    def create_driver(self, headless=False):
        """Create a standard Selenium Chrome driver configured for the Product and Link Collector modes."""
        chrome_options = Options()
        if headless:
            chrome_options.add_argument("--headless=new")

        chrome_options.add_argument("--start-maximized")
        chrome_options.add_argument("--disable-notifications")
        chrome_options.add_argument("--disable-popup-blocking")
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_argument("--window-size=1400,1000")
        chrome_options.page_load_strategy = "eager"
        chrome_options.add_argument("--blink-settings=imagesEnabled=false")
        chrome_options.add_argument("--disable-extensions")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--no-sandbox")

        driver = webdriver.Chrome(options=chrome_options)
        try:
            driver.set_page_load_timeout(15)
            driver.set_script_timeout(8)
        except Exception:
            pass
        return driver

    def normalize_url(self, raw_url, base_url, keep_query=False):
        """
        توحيد الروابط مع عدم تجاهل روابط التواصل.
        يدعم:
        - http / https
        - mailto / tel / sms / whatsapp / viber / skype
        - روابط نسبية
        - روابط protocol-relative مثل //example.com/page
        """
        if not raw_url:
            return None

        raw_url = raw_url.strip()
        if not raw_url:
            return None

        lower = raw_url.lower()

        blocked_prefixes = (
            "javascript:",
            "data:",
            "#",
        )

        if lower.startswith(blocked_prefixes):
            return None

        communication_schemes = (
            "mailto:",
            "tel:",
            "sms:",
            "whatsapp:",
            "viber:",
            "skype:",
        )

        if lower.startswith(communication_schemes):
            return raw_url

        absolute = urljoin(base_url, raw_url)
        absolute, _fragment = urldefrag(absolute)

        parsed = urlparse(absolute)

        if parsed.scheme not in ("http", "https"):
            return None

        path = re.sub(r"/{2,}", "/", parsed.path or "/")
        query = parsed.query if keep_query else ""

        normalized = urlunparse((
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            path,
            "",
            query,
            ""
        ))

        return normalized

    def is_http_url(self, url):
        """Return whether a URL uses the http or https scheme."""
        return urlparse(url).scheme in ("http", "https")

    def is_crawlable_url(self, url, start_url):
        """
        الرابط القابل للزيارة داخل المتصفح في وضع الشجرة.
        روابط التواصل والخارجية يتم حفظها كنتيجة، لكن لا يتم الدخول إليها عند تفعيل نفس الدومين فقط.
        """
        if not url or not self.is_http_url(url):
            return False

        if self.same_domain_only.get() and not self.is_same_domain(url, start_url):
            return False

        return True

    def is_same_domain(self, url, base_url):
        """Compare two URLs by normalized domain, treating www and non-www forms as equivalent."""
        return urlparse(url).netloc.lower() == urlparse(base_url).netloc.lower()

    def safe_int(self, value, default):
        """Convert a value to int and fall back to a default on invalid input."""
        try:
            return int(value)
        except Exception:
            return default
