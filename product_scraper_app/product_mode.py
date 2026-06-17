"""
Product extraction workflow mixin for selector-based and AI-assisted product collection.

This module was extracted from the original monolithic ProductScraperApp class.
It intentionally keeps method names and behavior stable so the public GUI flow
remains compatible while the codebase becomes easier to maintain and test.
"""

from .dependencies import *


class ProductModeMixin:
    """
    Product extraction workflow mixin for selector-based and AI-assisted product collection.

    The mixin expects to be combined by :class:`product_scraper_app.app.ProductScraperApp`,
    which provides shared Tkinter variables, runtime flags, and cross-mixin methods.
    """


    def validate_product_inputs(self):
        """Validate Product Mode inputs and return normalized runtime settings."""
        url = self.url_entry.get().strip()
        container_selector = self.container_entry.get().strip()
        product_selector = self.selector_entry.get().strip()
        filename = self.filename_entry.get().strip()
        folder = self.output_folder.get().strip()
        mode = self.product_extract_mode.get()

        if not url:
            raise ValueError("يجب إدخال رابط الكاتيجوري.")

        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            raise ValueError("رابط الكاتيجوري غير صحيح.")

        if mode == "selector":
            if not container_selector:
                raise ValueError("يجب إدخال CSS Selector الخاص بكونتينر المنتجات.")
            if not product_selector:
                raise ValueError("يجب إدخال CSS Selector الخاص برابط المنتج.")

        if not filename:
            raise ValueError("يجب إدخال اسم الملف.")

        if not os.path.isdir(folder):
            raise ValueError("مجلد الحفظ غير موجود.")

        if not self.save_csv.get() and not self.save_txt.get():
            raise ValueError("اختر نوع حفظ واحد على الأقل CSV أو TXT.")

        return url, container_selector, product_selector, filename, folder, mode

    def start_product_thread(self):
        """Start Product Mode scraping in a background thread."""
        thread = threading.Thread(target=self.run_product_scraper, daemon=True)
        thread.start()

    def run_product_scraper(self):
        """Run the complete Product Mode workflow for selector-based or AI-assisted extraction."""
        self.stop_requested = False
        self.force_stop_requested = False
        self.last_product_results = []
        self.set_running_state(True)
        driver = None

        try:
            self.root.after(0, lambda: self.log_box.delete("1.0", tk.END))
            url, container_selector, product_selector, filename, folder, mode = self.validate_product_inputs()

            self.log("بدء تشغيل المتصفح لوضع المنتجات...")
            driver = self.create_driver(self.headless.get())
            driver.get(url)

            if mode == "selector":
                self.log("وضع المنتجات: استخراج بالـ Selectors", level="INFO", step="PRODUCT_SELECTOR_MODE")

                self.log("جاري انتظار كونتينر المنتجات...")
                WebDriverWait(driver, 30).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, container_selector))
                )

                self.log("جاري انتظار روابط المنتجات...")
                WebDriverWait(driver, 30).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, product_selector))
                )

                self.scroll_to_bottom(driver, product_selector, container_selector)

                products = self.extract_products(driver, product_selector, container_selector)

            else:
                self.log("وضع المنتجات: استخراج ذكي بالـ AI بدون Selectors", level="AI", step="PRODUCT_AI_MODE")

                self.wait_page_ready(driver, 5)
                self.light_scroll(driver)

                products = self.extract_products_with_ai(driver, url)

            self.last_product_results = products

            if not products:
                raise RuntimeError("لم يتم العثور على أي منتجات. راجع الرابط أو السليكتور.")

            self.log(f"تم العثور على {len(products)} منتج بعد إزالة التكرارات.")

            if self.save_csv.get():
                self.save_products_to_csv(products, filename, folder)

            if self.save_txt.get():
                self.save_products_to_txt(products, filename, folder)

            self.log("تم الانتهاء من وضع المنتجات بنجاح.")
            self.root.after(0, lambda: messagebox.showinfo("تم", f"تم استخراج {len(products)} منتج بنجاح."))

        except Exception as e:
            if self.force_stop_requested:
                self.log_exception("تم قطع عملية جمع الروابط بالإيقاف الإجباري", e)
                self.save_last_completed_work(reason="force_stop")
            else:
                self.log_exception("خطأ أثناء التنفيذ", e)
                self.root.after(0, lambda err=str(e): messagebox.showerror("خطأ", err))

        finally:
            if driver:
                try:
                    driver.quit()
                except Exception:
                    pass
            self.current_driver = None
            self.set_running_state(False)

    def scroll_to_bottom(self, driver, product_selector, container_selector):
        """Scroll within the product area and click load-more controls until product loading stabilizes."""
        self.log("جاري تحميل المنتجات داخل كونتينر الأصناف فقط...")

        stable_count = 0
        last_product_count = 0

        while stable_count < 4 and not self.stop_requested:
            container = driver.find_element(By.CSS_SELECTOR, container_selector)

            driver.execute_script(
                "arguments[0].scrollIntoView({block: 'end'});",
                container
            )

            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            self.sleep_interruptible(0.6)

            clicked = self.click_load_more_buttons_inside_container(driver, container)

            container = driver.find_element(By.CSS_SELECTOR, container_selector)
            current_product_count = len(
                container.find_elements(By.CSS_SELECTOR, product_selector)
            )

            if clicked:
                self.log("تم الضغط على زر تحميل المزيد داخل كونتينر المنتجات.")
                stable_count = 0
                self.sleep_interruptible(0.9)
                continue

            if current_product_count > last_product_count:
                self.log(f"عدد المنتجات المحملة حاليًا: {current_product_count}")
                last_product_count = current_product_count
                stable_count = 0
            else:
                stable_count += 1

        self.log("تم الانتهاء من تحميل المنتجات داخل الكونتينر.")

    def click_load_more_buttons_inside_container(self, driver, container):
        """Find and click a likely load-more button inside the product container."""
        keywords = [
            "تحميل المزيد",
            "عرض المزيد",
            "مزيد",
            "المزيد",
            "show more",
            "load more",
            "view more",
            "more",
            "next",
            "التالي",
        ]

        clickable_elements = container.find_elements(
            By.CSS_SELECTOR,
            "button, a, div[role='button'], span[role='button']"
        )

        for element in clickable_elements:
            try:
                if not element.is_displayed() or not element.is_enabled():
                    continue

                text = element.text.strip().lower()
                aria_label = (element.get_attribute("aria-label") or "").strip().lower()
                title = (element.get_attribute("title") or "").strip().lower()
                class_name = (element.get_attribute("class") or "").strip().lower()
                data_testid = (element.get_attribute("data-testid") or "").strip().lower()
                data_action = (element.get_attribute("data-action") or "").strip().lower()

                combined = f"{text} {aria_label} {title} {class_name} {data_testid} {data_action}"

                if any(word.lower() in combined for word in keywords):
                    driver.execute_script(
                        "arguments[0].scrollIntoView({block: 'center'});",
                        element
                    )
                    self.sleep_interruptible(0.35)

                    driver.execute_script("arguments[0].click();", element)
                    return True

            except Exception:
                continue

        return False

    def extract_products(self, driver, product_selector, container_selector):
        """Extract product titles and URLs from the selected product container using CSS selectors."""
        self.log("جاري استخراج المنتجات من داخل الكونتينر فقط...")

        container = driver.find_element(By.CSS_SELECTOR, container_selector)
        elements = container.find_elements(By.CSS_SELECTOR, product_selector)

        products = []
        seen_links = set()

        for element in elements:
            title = element.text.strip()
            link = element.get_attribute("href")

            if not title:
                title = element.get_attribute("title") or "بدون اسم"

            if link and link not in seen_links:
                seen_links.add(link)
                products.append([title, link])

        return products

    def extract_products_with_ai(self, driver, start_url):
        """Extract candidate product links from the page and classify them using LLM or local rules."""
        self.log("بدء استخراج كل الروابط المرشحة من الصفحة للمنتجات بالـ AI...", level="AI", step="PRODUCT_AI_EXTRACT")

        raw_links = self.extract_all_candidate_product_links(driver, start_url)

        if not raw_links:
            self.log("لم يتم العثور على أي روابط مرشحة داخل الصفحة.", level="WARN", step="PRODUCT_AI_EMPTY")
            return []

        self.log(f"تم العثور على {len(raw_links)} رابط مرشح. جاري تصنيفها بالـ AI...", level="AI", step="PRODUCT_AI_CANDIDATES")

        rows = []

        for item in raw_links:
            if isinstance(item, dict):
                rows.append({
                    "url": item.get("url", ""),
                    "text": item.get("text", ""),
                    "context": item.get("context", ""),
                    "section": "product_ai_page",
                    "source_page": start_url,
                })
            else:
                rows.append({
                    "url": item,
                    "text": "",
                    "context": "",
                    "section": "product_ai_page",
                    "source_page": start_url,
                })

        self.classify_rows_with_ollama(rows, start_url, batch_size=3)

        products = []
        seen = set()

        for row in rows:
            url = row.get("url", "")
            ai_type = row.get("ai_type", "")
            confidence = float(row.get("confidence", 0) or 0)

            accepted_product_types = {"product", "product_page", "item", "product_link"}

            if ai_type in accepted_product_types and confidence >= 0.35 and url not in seen:
                seen.add(url)
                title = row.get("text") or row.get("ai_subtype") or "منتج بدون اسم"
                products.append([title, url])
                self.log(
                    f"AI اعتبر الرابط منتجًا | confidence={confidence}",
                    level="AI",
                    step="PRODUCT_AI_ACCEPT",
                    url=url
                )
            else:
                self.log(
                    f"AI تجاهل الرابط كمنتج | type={ai_type} | confidence={confidence}",
                    level="DEBUG",
                    step="PRODUCT_AI_SKIP",
                    url=url
                )

        self.log(f"AI انتهى من استخراج {len(products)} منتج.", level="AI", step="PRODUCT_AI_DONE")
        return products

    def extract_all_candidate_product_links(self, driver, base_url):
        """Collect candidate product links from DOM and Shadow DOM with product-oriented heuristics."""
        self.log("جمع روابط المنتجات المرشحة من DOM + Shadow DOM + الصفحة بالكامل...", level="AI", step="PRODUCT_AI_DOM_SCAN")

        script = """
        const results = [];
        const seen = new Set();

        function addLink(a, source) {
            if (!a) return;

            const href = a.href || a.getAttribute('href');
            if (!href || seen.has(href)) return;

            const rect = a.getBoundingClientRect ? a.getBoundingClientRect() : {};
            const text = (a.innerText || a.textContent || '').trim();
            const aria = a.getAttribute('aria-label') || '';
            const title = a.getAttribute('title') || '';
            const cls = a.getAttribute('class') || '';
            const id = a.getAttribute('id') || '';

            let parentText = '';
            let parentClass = '';

            try {
                let p = a.closest(
                    'salla-product-card, product-card, .s-product-card-entry, .s-product-card-content, .product, .product-card, [class*="product"], [class*="Product"]'
                );
                if (p) {
                    parentText = (p.innerText || p.textContent || '').trim().slice(0, 500);
                    parentClass = p.getAttribute('class') || p.tagName || '';
                }
            } catch(e) {}

            seen.add(href);

            results.push({
                href: href,
                text: text,
                aria: aria,
                title: title,
                class_name: cls,
                id: id,
                parent_text: parentText,
                parent_class: parentClass,
                source: source,
                visible: !!(rect && rect.width !== 0 && rect.height !== 0)
            });
        }

        function walk(root, source) {
            if (!root) return;

            try {
                root.querySelectorAll('a[href]').forEach(a => addLink(a, source));
            } catch(e) {}

            try {
                root.querySelectorAll('*').forEach(el => {
                    if (el.shadowRoot) {
                        walk(el.shadowRoot, 'shadow:' + el.tagName.toLowerCase());
                    }
                });
            } catch(e) {}
        }

        walk(document, 'document');
        return results;
        """

        try:
            raw_items = driver.execute_script(script) or []
        except Exception as e:
            self.log_exception("فشل فحص DOM/Shadow DOM، سيتم الرجوع إلى Selenium العادي", e)
            raw_items = []

        links = []
        seen = set()

        product_hints = [
            "product",
            "products",
            "s-product",
            "product-card",
            "salla-product",
            "add to cart",
            "add-to-cart",
            "sku",
            "item",
            "/p/",
            "/product",
            "منتج",
            "السلة",
            "أضف",
            "اضف",
            "شراء",
            "تفاصيل",
        ]

        for item in raw_items:
            try:
                href = item.get("href", "")
                normalized = self.normalize_url(
                    href,
                    base_url,
                    keep_query=self.include_query_params.get()
                )

                if not normalized:
                    continue

                if not self.is_http_url(normalized):
                    continue

                if not self.is_same_domain(normalized, base_url):
                    continue

                if normalized in seen:
                    continue

                combined = " ".join([
                    normalized,
                    item.get("text", ""),
                    item.get("aria", ""),
                    item.get("title", ""),
                    item.get("class_name", ""),
                    item.get("id", ""),
                    item.get("parent_text", ""),
                    item.get("parent_class", ""),
                    item.get("source", ""),
                ]).lower()

                if any(h.lower() in combined for h in product_hints):
                    seen.add(normalized)
                    links.append({
                        "url": normalized,
                        "text": item.get("text") or item.get("title") or item.get("parent_text", "")[:120],
                        "context": combined[:800],
                    })

            except Exception as e:
                self.log_exception("خطأ أثناء تحليل رابط مرشح من DOM", e)

        if not links:
            self.log("لم يتم العثور على روابط بقرائن منتجات، سيتم إرسال كل روابط نفس الدومين للـ AI.", level="WARN", step="PRODUCT_AI_FALLBACK_ALL_INTERNAL")

            for item in raw_items:
                try:
                    href = item.get("href", "")
                    normalized = self.normalize_url(
                        href,
                        base_url,
                        keep_query=self.include_query_params.get()
                    )

                    if (
                        normalized
                        and self.is_http_url(normalized)
                        and self.is_same_domain(normalized, base_url)
                        and normalized not in seen
                    ):
                        seen.add(normalized)
                        links.append({
                            "url": normalized,
                            "text": item.get("text") or item.get("title") or "",
                            "context": " ".join([
                                normalized,
                                item.get("text", ""),
                                item.get("title", ""),
                                item.get("parent_text", ""),
                                item.get("parent_class", ""),
                                item.get("source", ""),
                            ])[:800],
                        })

                except Exception:
                    continue

        self.log(f"عدد روابط المنتجات المرشحة بعد فحص DOM/Shadow DOM: {len(links)}", level="AI", step="PRODUCT_AI_CANDIDATE_COUNT")

        return links

    def save_products_to_csv(self, products, filename, folder):
        """Save extracted products to a CSV file with UTF-8 BOM encoding."""
        full_path = os.path.join(folder, f"{filename}.csv")

        with open(full_path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow(["Product Name", "URL"])
            writer.writerows(products)

        self.log(f"تم حفظ CSV: {full_path}", level="SAVE", step="CSV")

    def save_products_to_txt(self, products, filename, folder):
        """Save extracted products to a human-readable TXT file."""
        full_path = os.path.join(folder, f"{filename}.txt")

        with open(full_path, "w", encoding="utf-8") as file:
            for title, link in products:
                file.write("اسم المنتج:\n")
                file.write(f"{title}\n\n")
                file.write("رابط المنتج:\n")
                file.write(f"{link}\n\n")
                file.write("-" * 60 + "\n\n")

        self.log(f"تم حفظ TXT: {full_path}", level="SAVE", step="TXT")
