"""
Link Collector workflow mixin for single-page extraction, tree crawling, classification, and exports.

This module was extracted from the original monolithic ProductScraperApp class.
It intentionally keeps method names and behavior stable so the public GUI flow
remains compatible while the codebase becomes easier to maintain and test.
"""

from .dependencies import *


class LinkCollectorMixin:
    """
    Link Collector workflow mixin for single-page extraction, tree crawling, classification, and exports.

    The mixin expects to be combined by :class:`product_scraper_app.app.ProductScraperApp`,
    which provides shared Tkinter variables, runtime flags, and cross-mixin methods.
    """


    def validate_links_inputs(self):
        """Validate Link Collector inputs and return crawl settings."""
        url = self.links_url_entry.get().strip()
        filename = self.links_filename_entry.get().strip()
        folder = self.output_folder.get().strip()

        if not url:
            raise ValueError("يجب إدخال رابط الصفحة أو الموقع.")

        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            raise ValueError("الرابط غير صحيح. يجب أن يبدأ بـ http أو https.")

        if not filename:
            raise ValueError("يجب إدخال اسم ملف الروابط.")

        if not os.path.isdir(folder):
            raise ValueError("مجلد الحفظ غير موجود.")

        if not self.collect_header.get() and not self.collect_footer.get() and not self.collect_body.get():
            raise ValueError("اختر نطاقًا واحدًا على الأقل: Header أو Footer أو Body.")

        if not self.save_links_csv.get() and not self.save_links_txt.get() and not self.save_links_json.get():
            raise ValueError("اختر نوع حفظ واحد على الأقل.")

        max_depth = self.safe_int(self.max_depth_spin.get(), 2)
        max_pages = self.safe_int(self.max_pages_spin.get(), 100)
        page_wait = self.safe_int(self.page_wait_spin.get(), 2)

        if max_depth < 0:
            max_depth = 0
        if max_pages < 1:
            max_pages = 1
        if page_wait < 0:
            page_wait = 0

        if self.use_ollama_ai.get():
            ollama_base = self.ollama_url.get().strip().rstrip("/")
            ollama_model = self.ollama_model.get().strip()
            if not ollama_base:
                raise ValueError("يجب إدخال رابط Ollama URL.")
            if not ollama_model:
                raise ValueError("يجب إدخال اسم موديل Ollama.")
            if not ollama_base.startswith(("http://", "https://")):
                raise ValueError("Ollama URL يجب أن يبدأ بـ http:// أو https://")

        return url, filename, folder, max_depth, max_pages, page_wait

    def start_links_thread(self):
        """Start Link Collector mode in a background thread."""
        thread = threading.Thread(target=self.run_link_collector, daemon=True)
        thread.start()

    def run_link_collector(self):
        """Run the full Link Collector workflow for single-page or tree-crawl collection."""
        self.stop_requested = False
        self.force_stop_requested = False
        self.last_link_results = []
        self.last_link_tree = None
        self.set_running_state(True)
        driver = None

        try:
            self.root.after(0, lambda: self.log_box.delete("1.0", tk.END))
            url, filename, folder, max_depth, max_pages, page_wait = self.validate_links_inputs()
            self.last_link_filename = filename
            self.last_link_folder = folder

            self.log("بدء تشغيل المتصفح لوضع جمع الروابط...", level="STEP", step="BROWSER")
            driver = self.create_driver(self.links_headless.get())
            self.current_driver = driver

            if self.tree_mode.get():
                results, tree = self.crawl_site_tree(
                    driver=driver,
                    start_url=url,
                    max_depth=max_depth,
                    max_pages=max_pages,
                    page_wait=page_wait,
                )
            else:
                self.log("وضع الصفحة الواحدة: جاري جمع الروابط من الصفحة المرسلة فقط...", level="STEP", step="SINGLE_PAGE", url=url)
                driver.get(url)
                self.wait_page_ready(driver, page_wait)
                self.light_scroll(driver)
                links_by_section = self.extract_links_from_selected_sections(driver, url)
                results = []
                tree = {
                    "url": url,
                    "depth": 0,
                    "children": []
                }

                for section, links in links_by_section.items():
                    for link in links:
                        results.append({
                            "source_url": url,
                            "source_depth": 0,
                            "section": section,
                            "url": link,
                        })
                        self.last_link_results = results[:]
                        tree["children"].append({
                            "url": link,
                            "section": section,
                            "depth": 1,
                            "children": []
                        })

            self.last_link_results = results[:]
            self.last_link_tree = tree
            unique_results = self.unique_link_rows(results)

            self.log(f"إجمالي الروابط بعد إزالة التكرارات: {len(unique_results)}", level="OK", step="DEDUP")

            if self.use_ollama_ai.get() and unique_results:
                self.log("تم تفعيل AI: بدء تصنيف كل الروابط عبر Ollama.", level="AI", step="START")
                self.classify_rows_with_ollama(unique_results, start_url=url)
                self.add_classification_summary_to_tree(tree, unique_results)
            else:
                self.log("AI غير مفعل أو لا توجد روابط: سيتم استخدام التصنيف بالقواعد فقط.", level="WARN", step="RULES")
                self.apply_rule_classification_to_rows(unique_results, start_url=url)

            if self.save_links_csv.get():
                self.save_links_to_csv(unique_results, filename, folder)

            if self.save_links_txt.get():
                self.save_links_to_txt(unique_results, filename, folder)

            if self.save_links_json.get():
                self.save_tree_to_json(tree, filename, folder)
                self.save_classified_links_to_json(unique_results, filename, folder)

            self.last_link_results = unique_results[:]
            self.last_link_tree = tree
            self.log("تم الانتهاء من جمع الروابط بنجاح.", level="OK", step="DONE")
            self.root.after(
                0,
                lambda: messagebox.showinfo("تم", f"تم جمع {len(unique_results)} رابط بعد إزالة التكرارات.")
            )

        except Exception as e:
            self.log_exception("خطأ أثناء التنفيذ", e)
            self.root.after(0, lambda err=str(e): messagebox.showerror("خطأ", err))

        finally:
            if driver:
                driver.quit()
            self.set_running_state(False)

    def crawl_site_tree(self, driver, start_url, max_depth, max_pages, page_wait):
        """Traverse internal pages breadth-first up to the configured depth and page limits."""
        self.log(
            f"وضع الشجرة مفعل: العمق الأقصى = {max_depth}, أقصى صفحات = {max_pages}"
        )

        visited_pages = set()
        queued_pages = set()

        results = []
        tree_root = {
            "url": start_url,
            "depth": 0,
            "children": []
        }

        queue = deque()
        queue.append((start_url, 0, tree_root))
        queued_pages.add(start_url)

        while queue and len(visited_pages) < max_pages and not self.stop_requested:
            current_url, depth, node = queue.popleft()
            if self.force_stop_requested:
                self.log("تم إيقاف دورة الشجرة إجباريًا قبل فتح الصفحة التالية.", level="FORCE", step="BREAK")
                break

            if current_url in visited_pages:
                self.log("تخطي صفحة سبق زيارتها وسحب محتواها.", level="SKIP", step="VISITED", url=current_url)
                continue

            if not self.is_crawlable_url(current_url, start_url):
                self.log("تخطي صفحة غير قابلة للزحف أو خارج النطاق.", level="SKIP", step="NOT_CRAWLABLE", url=current_url)
                continue

            self.log(f"فتح صفحة [{len(visited_pages) + 1}/{max_pages}] عمق {depth}", level="STEP", step="OPEN_PAGE", url=current_url)

            try:
                driver.get(current_url)
                if not self.wait_page_ready(driver, page_wait):
                    self.log("تم قطع انتظار الصفحة بسبب طلب الإيقاف.", level="STOP", step="WAIT_STOP", url=current_url)
                    break
                if not self.light_scroll(driver):
                    self.log("تم قطع Scroll الصفحة بسبب طلب الإيقاف.", level="STOP", step="SCROLL_STOP", url=current_url)
                    break
            except WebDriverException as e:
                if self.force_stop_requested:
                    self.log("تم قطع فتح الصفحة بسبب الإيقاف الإجباري.", level="FORCE", step="OPEN_ABORTED", url=current_url)
                    break
                node["error"] = str(e)
                self.log_exception("تعذر فتح الصفحة", e, url=current_url)
                continue

            visited_pages.add(current_url)
            self.log("تم تسجيل الصفحة كـ visited بعد فتحها وسحب محتواها.", level="OK", step="VISITED", url=current_url)

            links_by_section = self.extract_links_from_selected_sections(driver, current_url)

            child_links_ordered = []

            for section, links in links_by_section.items():
                self.log(f"القسم {section}: تم العثور على {len(links)} رابط قبل فلترة التصفح.", level="INFO", step="SECTION")
                for link in links:
                    results.append({
                        "source_url": current_url,
                        "source_depth": depth,
                        "section": section,
                        "url": link,
                    })

                    if link not in child_links_ordered:
                        child_links_ordered.append(link)

            for link in child_links_ordered:
                child_node = {
                    "url": link,
                    "section": self.detect_link_section(links_by_section, link),
                    "depth": depth + 1,
                    "children": []
                }
                node["children"].append(child_node)

                if depth + 1 > max_depth:
                    self.log("عدم إضافة للانتظار: تعدى العمق المسموح.", level="SKIP", step="MAX_DEPTH", url=link)
                    continue

                if link in visited_pages:
                    self.log("عدم إضافة للانتظار: سبق زيارة الرابط وسحب محتواه.", level="SKIP", step="ALREADY_VISITED", url=link)
                    continue

                if link in queued_pages:
                    self.log("عدم إضافة للانتظار: الرابط موجود بالفعل في قائمة الانتظار.", level="SKIP", step="ALREADY_QUEUED", url=link)
                    continue

                if len(visited_pages) + len(queue) >= max_pages:
                    self.log("عدم إضافة للانتظار: تم الوصول للحد الأقصى للصفحات.", level="SKIP", step="MAX_PAGES", url=link)
                    continue

                if not self.is_crawlable_url(link, start_url):
                    self.log("تم حفظ الرابط كنتيجة فقط ولن يتم زيارته لأنه غير قابل للزحف كصفحة.", level="INFO", step="RESULT_ONLY", url=link)
                    continue

                queue.append((link, depth + 1, child_node))
                queued_pages.add(link)
                self.log("تمت إضافة الرابط إلى قائمة الانتظار.", level="OK", step="QUEUE", url=link)

            self.last_link_results = results[:]
            self.last_link_tree = tree_root
            self.log(f"تم استخراج {len(child_links_ordered)} رابط فريد من الصفحة الحالية. visited={len(visited_pages)} queue={len(queue)}", level="OK", step="PAGE_DONE")

        if self.stop_requested:
            self.log("تم إيقاف عملية الشجرة بواسطة المستخدم. سيتم حفظ ما تم جمعه.", level="WARN", step="STOP")

        return results, tree_root

    def wait_page_ready(self, driver, page_wait):
        """Wait for a page to become interactive or complete, then apply optional extra wait."""
        try:
            WebDriverWait(driver, 6).until(
                lambda d: d.execute_script("return document.readyState") in ("interactive", "complete")
            )
        except Exception:
            self.log("انتهى انتظار جاهزية الصفحة بدون تأكيد كامل، سيتم المتابعة لتسريع العمل.", level="WARN", step="READY_TIMEOUT")

        if page_wait > 0:
            return self.sleep_interruptible(page_wait)
        return not self.stop_requested

    def light_scroll(self, driver):
        """
        Scroll سريع لتحفيز Lazy Loading بدون تعطيل الواجهة.
        يرجع False إذا تم طلب الإيقاف أثناء الـ Scroll.
        """
        try:
            last_height = driver.execute_script("return document.body.scrollHeight")
            stable = 0

            while stable < 1 and not self.stop_requested:
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                if not self.sleep_interruptible(0.25):
                    return False
                new_height = driver.execute_script("return document.body.scrollHeight")

                if new_height == last_height:
                    stable += 1
                else:
                    stable = 0
                    last_height = new_height

            driver.execute_script("window.scrollTo(0, 0);")
            return not self.stop_requested
        except Exception as e:
            self.log(f"فشل Scroll الخفيف وسيتم المتابعة: {e}", level="WARN", step="SCROLL")
            return not self.stop_requested

    def extract_links_from_selected_sections(self, driver, base_url):
        """Extract links from the selected page sections: header, footer, and/or body."""
        result = {}

        if self.collect_header.get():
            result["header"] = self.extract_links_from_area(driver, base_url, "header, [role='banner'], nav, .header, #header, [class*='header'], [id*='header'], salla-header")

        if self.collect_footer.get():
            result["footer"] = self.extract_links_from_area(driver, base_url, "footer, [role='contentinfo'], .footer, #footer, [class*='footer'], [id*='footer'], salla-footer")

        if self.collect_body.get():
            # body بدون header/footer قدر الإمكان، ثم main/content كأولوية.
            result["body"] = self.extract_body_links(driver, base_url)

        return result

    def extract_links_from_area(self, driver, base_url, area_selector):
        """Extract links from elements matching one section selector."""
        links = []
        seen = set()

        try:
            areas = driver.find_elements(By.CSS_SELECTOR, area_selector)
        except Exception:
            areas = []

        self.log(f"فحص نطاق: {area_selector} | عدد العناصر المطابقة: {len(areas)}")

        for area in areas:
            for link in self.extract_links_from_element(area, base_url):
                if link not in seen:
                    seen.add(link)
                    links.append(link)

        self.log(f"تم استخراج {len(links)} رابط من النطاق: {area_selector}")
        return links

    def extract_body_links(self, driver, base_url):
        """Extract body/main content links while excluding header/footer duplicates."""
        links = []
        seen = set()

        selectors = [
            "main",
            "[role='main']",
            "#main",
            "#main-content",
            ".main",
            ".main-content",
            ".content",
            "body",
        ]

        chosen_elements = []

        for selector in selectors:
            try:
                chosen_elements = driver.find_elements(By.CSS_SELECTOR, selector)
            except Exception:
                chosen_elements = []

            if chosen_elements:
                break

        for element in chosen_elements:
            for link in self.extract_links_from_element(element, base_url):
                if link not in seen:
                    seen.add(link)
                    links.append(link)

        # حذف روابط الهيدر والفوتر من body لتقليل التكرار عند اختيار الثلاثة
        header_footer = set()
        for selector in ["header, [role='banner'], nav, .header, #header, [class*='header'], [id*='header'], salla-header", "footer, [role='contentinfo'], .footer, #footer, [class*='footer'], [id*='footer'], salla-footer"]:
            try:
                for area in driver.find_elements(By.CSS_SELECTOR, selector):
                    header_footer.update(self.extract_links_from_element(area, base_url))
            except Exception:
                pass

        return [link for link in links if link not in header_footer]

    def extract_links_from_element(self, element, base_url):
        """
        استخراج موسع للروابط من أي عنصر:
        - href من a / area / link
        - src من iframe / script / img / source عند وجود روابط كاملة
        - data-* الشائعة
        - onclick
        - Shadow DOM إن وجد
        """
        found = []
        seen = set()

        def add_link(raw_value):
            try:
                normalized = self.normalize_url(
                    raw_value,
                    base_url,
                    keep_query=self.include_query_params.get()
                )
                if normalized and normalized not in seen:
                    seen.add(normalized)
                    found.append(normalized)
            except Exception:
                pass

        selectors_and_attrs = [
            ("a[href], area[href], link[href]", "href"),
            ("iframe[src], frame[src], source[src], img[src], script[src]", "src"),
            ("*[data-href]", "data-href"),
            ("*[data-url]", "data-url"),
            ("*[data-link]", "data-link"),
            ("*[data-route]", "data-route"),
            ("*[data-target]", "data-target"),
            ("*[data-redirect]", "data-redirect"),
            ("*[data-whatsapp]", "data-whatsapp"),
            ("*[data-phone]", "data-phone"),
        ]

        for selector, attr in selectors_and_attrs:
            try:
                items = element.find_elements(By.CSS_SELECTOR, selector)
            except Exception:
                items = []

            for item in items:
                try:
                    add_link(item.get_attribute(attr))
                except Exception:
                    continue

        try:
            candidates = element.find_elements(By.CSS_SELECTOR, "*")
        except Exception:
            candidates = []

        for item in candidates:
            try:
                onclick = item.get_attribute("onclick") or ""
                urls = re.findall(r"""['"]((?:https?://|mailto:|tel:|sms:|whatsapp:|//|/)[^'"]+)['"]""", onclick, flags=re.I)
                for raw in urls:
                    add_link(raw)
            except Exception:
                continue

        try:
            js_links = element.parent.execute_script(
                """
                const root = arguments[0];
                const results = [];

                function push(value) {
                    if (value && typeof value === 'string') {
                        results.push(value);
                    }
                }

                function scan(node) {
                    if (!node) return;

                    if (node.getAttribute) {
                        push(node.getAttribute('href'));
                        push(node.getAttribute('src'));
                        push(node.getAttribute('data-href'));
                        push(node.getAttribute('data-url'));
                        push(node.getAttribute('data-link'));
                        push(node.getAttribute('data-route'));
                        push(node.getAttribute('data-target'));
                        push(node.getAttribute('data-redirect'));
                        push(node.getAttribute('data-whatsapp'));
                        push(node.getAttribute('data-phone'));
                        push(node.getAttribute('onclick'));
                    }

                    if (node.shadowRoot) {
                        scan(node.shadowRoot);
                    }

                    const children = node.children || [];
                    for (const child of children) {
                        scan(child);
                    }

                    if (node.querySelectorAll) {
                        const anchors = node.querySelectorAll('a[href], area[href], link[href]');
                        for (const a of anchors) {
                            push(a.href || a.getAttribute('href'));
                        }
                    }
                }

                scan(root);
                return results;
                """,
                element
            ) or []

            for raw in js_links:
                if isinstance(raw, str) and ("http" in raw or "/" in raw or "tel:" in raw or "mailto:" in raw or "whatsapp:" in raw):
                    matches = re.findall(r"""((?:https?://|mailto:|tel:|sms:|whatsapp:|//|/)[^\s'"<>]+)""", raw, flags=re.I)
                    if matches:
                        for match in matches:
                            add_link(match)
                    else:
                        add_link(raw)
        except Exception:
            pass

        return found

    def detect_link_section(self, links_by_section, link):
        """Return the section name in which a link was found."""
        for section, links in links_by_section.items():
            if link in links:
                return section
        return "unknown"

    def unique_link_rows(self, rows):
        """Remove duplicate link rows by URL while preserving first occurrence order."""
        seen = set()
        unique = []

        for row in rows:
            key = row["url"]
            if key in seen:
                continue

            seen.add(key)
            unique.append(row)

        return unique

    def apply_rule_classification_to_rows(self, rows, start_url):
        """Apply local rule-based classification to rows before optional LLM enhancement."""
        for row in rows:
            rule = self.rule_classify_url(row.get("url", ""), start_url)
            row.update({
                "rule_type": rule.get("type", "unknown"),
                "ai_type": rule.get("type", "unknown"),
                "ai_subtype": rule.get("subtype", ""),
                "crawlable": rule.get("crawlable", False),
                "confidence": rule.get("confidence", 0.0),
                "reason": rule.get("reason", ""),
            })

    def classify_rows_with_ollama(self, rows, start_url):
        """Classify link rows in batches using the configured LLM, with local-rule fallback on failures."""
        self.apply_rule_classification_to_rows(rows, start_url)

        base_url = self.ollama_url.get().strip().rstrip("/")
        model = self.ollama_model.get().strip()
        batch_size = max(1, self.safe_int(self.ollama_batch_size.get(), 10))
        timeout = max(10, self.safe_int(self.ollama_timeout.get(), 90))

        self.log(
            f"بدء تصنيف Ollama لكل الروابط | endpoint={base_url}/api/generate | model={model} | عدد الروابط={len(rows)} | batch={batch_size} | timeout={timeout}s",
            level="AI",
            step="OLLAMA_START"
        )

        total = len(rows)
        for start in range(0, total, batch_size):
            if self.stop_requested:
                self.log("تم إيقاف تصنيف Ollama بواسطة المستخدم. سيتم حفظ ما تم تصنيفه من الدفعات المكتملة.", level="WARN", step="OLLAMA_STOP")
                self.last_link_results = rows[:]
                self.save_last_completed_work(reason="ai_stop")
                break

            batch = rows[start:start + batch_size]
            urls = [row.get("url", "") for row in batch]
            self.log(f"Ollama: تصنيف روابط {start + 1} إلى {min(start + batch_size, total)} من {total}", level="AI", step="BATCH")

            try:
                classified = self.ollama_classify_batch(
                    urls=urls,
                    start_url=start_url,
                    base_url=base_url,
                    model=model,
                    timeout=timeout,
                )

                by_url = {
                    item.get("url"): item
                    for item in classified
                    if isinstance(item, dict) and item.get("url")
                }

                self.log(f"Ollama: تم استلام {len(by_url)} تصنيف من أصل {len(batch)} في هذه الدفعة.", level="AI", step="BATCH_RESULT")
                for row in batch:
                    item = by_url.get(row.get("url", ""))
                    if not item:
                        row["reason"] = f"{row.get('reason', '')} | Ollama لم يرجع تصنيفًا لهذا الرابط"
                        self.log("Ollama لم يرجع تصنيفًا لهذا الرابط؛ سيتم الاحتفاظ بتصنيف القواعد.", level="WARN", step="AI_MISSING_ITEM", url=row.get("url", ""))
                        continue

                    row.update({
                        "ai_type": item.get("type") or row.get("ai_type", "unknown"),
                        "ai_subtype": item.get("subtype") or row.get("ai_subtype", ""),
                        "crawlable": bool(item.get("crawlable", row.get("crawlable", False))),
                        "confidence": item.get("confidence", row.get("confidence", 0.0)),
                        "reason": item.get("reason") or row.get("reason", ""),
                    })

                self.last_link_results = rows[:]

            except Exception as e:
                self.log_exception("Ollama: فشل تصنيف الدفعة، سيتم استخدام القواعد الاحتياطية", e)

        self.log("انتهى تصنيف Ollama للروابط.", level="AI", step="OLLAMA_DONE")

    def ollama_classify_batch(self, urls, start_url, base_url, model, timeout):
        """Classify a batch of link rows through the centralized LLM prompt and return normalized items."""
        endpoint = f"{base_url}/api/generate"
        batch_items = []

        for row in rows_or_urls:
            if isinstance(row, dict):
                batch_items.append({
                    "url": row.get("url", ""),
                    "text": row.get("text", ""),
                    "context": row.get("context", "")
                })
            else:
                batch_items.append({
                    "url": row,
                    "text": "",
                    "context": ""
                })
        prompt = f"""
You are a strict URL classifier for a website crawler.

Start website URL:
{start_url}

Classify EVERY url in the list below.
Return JSON only. No markdown. No explanation outside JSON.

Allowed type values:
internal_page, product, category, image, pdf, whatsapp, phone, email, social, external, file, script, asset, unknown

Rules:
- whatsapp includes wa.me, api.whatsapp.com, whatsapp: links.
- phone includes tel: links.
- email includes mailto: links.
- image includes jpg, jpeg, png, gif, webp, svg, avif, ico.
- pdf includes .pdf.
- social includes Facebook, Instagram, X/Twitter, TikTok, Snapchat, YouTube, LinkedIn.
- product means a product detail page.
- category means category/listing/collection/brand page.
- internal_page means normal same-domain page.
- crawlable should be true only for normal http/https pages that a browser can visit as content pages; false for contact links, images, files, scripts, assets.
- confidence must be a number between 0 and 1.

Return this exact shape:
{{
  "items": [
    {{
      "url": "exact original url",
      "type": "one allowed type",
      "subtype": "short subtype",
      "crawlable": true,
      "confidence": 0.9,
      "reason": "short reason"
    }}
  ]
}}

URLs:
{json.dumps(batch_items, ensure_ascii=False)}
""".strip()

        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0,
                "num_ctx": 4096
            }
        }

        request = Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        self.log(f"إرسال طلب إلى Ollama بعدد {len(urls)} رابط.", level="AI", step="REQUEST", url=endpoint)
        with urlopen(request, timeout=timeout) as response:
            status_code = getattr(response, "status", "unknown")
            raw = response.read().decode("utf-8", errors="replace")
        self.log(f"تم استلام رد Ollama | status={status_code} | bytes={len(raw)}", level="AI", step="RESPONSE")

        outer = json.loads(raw)
        response_text = outer.get("response", "").strip()
        if not response_text:
            raise RuntimeError("Ollama response is empty")

        parsed = json.loads(response_text)
        items = parsed.get("items", [])
        if not isinstance(items, list):
            raise RuntimeError("Ollama JSON does not contain items list")

        return items

    def rule_classify_url(self, url, start_url):
        """Classify a URL locally by scheme, file extension, platform, domain relationship, and path patterns."""
        lower = (url or "").lower()
        parsed = urlparse(url)
        path = parsed.path.lower()

        image_exts = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".avif", ".ico", ".bmp", ".tiff")
        file_exts = (".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".zip", ".rar", ".7z", ".csv", ".txt", ".xml")
        script_asset_exts = (".js", ".css", ".woff", ".woff2", ".ttf", ".eot")

        social_domains = (
            "facebook.com", "instagram.com", "twitter.com", "x.com", "tiktok.com",
            "snapchat.com", "youtube.com", "youtu.be", "linkedin.com", "pinterest.com"
        )

        if lower.startswith("mailto:"):
            return {"type": "email", "subtype": "mailto", "crawlable": False, "confidence": 1.0, "reason": "رابط بريد إلكتروني"}
        if lower.startswith("tel:"):
            return {"type": "phone", "subtype": "tel", "crawlable": False, "confidence": 1.0, "reason": "رابط هاتف"}
        if lower.startswith(("sms:", "whatsapp:")):
            subtype = "whatsapp" if lower.startswith("whatsapp:") else "sms"
            return {"type": "whatsapp" if subtype == "whatsapp" else "phone", "subtype": subtype, "crawlable": False, "confidence": 1.0, "reason": "رابط تواصل"}
        if "wa.me/" in lower or "api.whatsapp.com" in lower or "web.whatsapp.com" in lower:
            return {"type": "whatsapp", "subtype": "wa.me", "crawlable": False, "confidence": 1.0, "reason": "رابط واتساب"}

        if path.endswith(image_exts):
            return {"type": "image", "subtype": path.rsplit(".", 1)[-1], "crawlable": False, "confidence": 1.0, "reason": "امتداد صورة"}
        if path.endswith(".pdf"):
            return {"type": "pdf", "subtype": "pdf", "crawlable": False, "confidence": 1.0, "reason": "ملف PDF"}
        if path.endswith(script_asset_exts):
            return {"type": "asset", "subtype": path.rsplit(".", 1)[-1], "crawlable": False, "confidence": 1.0, "reason": "ملف asset/script"}
        if path.endswith(file_exts):
            return {"type": "file", "subtype": path.rsplit(".", 1)[-1], "crawlable": False, "confidence": 1.0, "reason": "ملف قابل للتحميل"}

        netloc = parsed.netloc.lower()
        if any(domain in netloc for domain in social_domains):
            return {"type": "social", "subtype": netloc, "crawlable": False, "confidence": 0.95, "reason": "رابط سوشيال ميديا"}

        if parsed.scheme in ("http", "https"):
            same = self.is_same_domain(url, start_url)
            if not same:
                return {"type": "external", "subtype": netloc, "crawlable": False, "confidence": 0.9, "reason": "رابط خارجي"}

            product_hints = ("/product", "/products", "/p/", "/item", "/sku", "/prd")
            category_hints = ("/category", "/categories", "/cat", "/collection", "/collections", "/brand", "/brands", "/c")
            if any(hint in path for hint in product_hints):
                return {"type": "product", "subtype": "same-domain", "crawlable": True, "confidence": 0.75, "reason": "رابط داخلي يبدو كمنتج"}
            if any(hint in path for hint in category_hints):
                return {"type": "category", "subtype": "same-domain", "crawlable": True, "confidence": 0.75, "reason": "رابط داخلي يبدو كتصنيف"}

            return {"type": "internal_page", "subtype": "same-domain", "crawlable": True, "confidence": 0.8, "reason": "رابط داخلي عادي"}

        return {"type": "unknown", "subtype": "", "crawlable": False, "confidence": 0.2, "reason": "نوع غير معروف"}

    def add_classification_summary_to_tree(self, tree, rows):
        """Attach link classification summaries to the saved crawl tree."""
        by_url = {row.get("url"): row for row in rows}

        def walk(node):
            row = by_url.get(node.get("url"))
            if row:
                node["classification"] = {
                    "rule_type": row.get("rule_type", ""),
                    "ai_type": row.get("ai_type", ""),
                    "ai_subtype": row.get("ai_subtype", ""),
                    "crawlable": row.get("crawlable", False),
                    "confidence": row.get("confidence", ""),
                    "reason": row.get("reason", ""),
                }
            for child in node.get("children", []):
                walk(child)

        walk(tree)

    def save_links_to_csv(self, rows, filename, folder):
        """Save collected links and classification fields to a CSV file."""
        full_path = os.path.join(folder, f"{filename}.csv")

        with open(full_path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow([
                "URL",
                "Source URL",
                "Source Depth",
                "Section",
                "Rule Type",
                "AI Type",
                "AI Subtype",
                "Crawlable",
                "Confidence",
                "Reason",
            ])
            for row in rows:
                writer.writerow([
                    row.get("url", ""),
                    row.get("source_url", ""),
                    row.get("source_depth", ""),
                    row.get("section", ""),
                    row.get("rule_type", ""),
                    row.get("ai_type", ""),
                    row.get("ai_subtype", ""),
                    row.get("crawlable", ""),
                    row.get("confidence", ""),
                    row.get("reason", ""),
                ])

        self.log(f"تم حفظ روابط CSV: {full_path}")

    def save_links_to_txt(self, rows, filename, folder):
        """Save collected links and classification fields to a TXT report."""
        full_path = os.path.join(folder, f"{filename}.txt")

        with open(full_path, "w", encoding="utf-8") as file:
            for row in rows:
                file.write(f"URL: {row.get('url', '')}\n")
                file.write(f"Section: {row.get('section', '')}\n")
                file.write(f"Source: {row.get('source_url', '')}\n")
                file.write(f"Rule Type: {row.get('rule_type', '')}\n")
                file.write(f"AI Type: {row.get('ai_type', '')}\n")
                file.write(f"AI Subtype: {row.get('ai_subtype', '')}\n")
                file.write(f"Crawlable: {row.get('crawlable', '')}\n")
                file.write(f"Confidence: {row.get('confidence', '')}\n")
                file.write(f"Reason: {row.get('reason', '')}\n")
                file.write("-" * 80 + "\n")

        self.log(f"تم حفظ روابط TXT: {full_path}")

    def save_classified_links_to_json(self, rows, filename, folder):
        """Save classified link rows to a JSON file."""
        full_path = os.path.join(folder, f"{filename}_classified_links.json")

        with open(full_path, "w", encoding="utf-8") as file:
            json.dump(rows, file, ensure_ascii=False, indent=2)

        self.log(f"تم حفظ تصنيف الروابط JSON: {full_path}")

    def save_tree_to_json(self, tree, filename, folder):
        """Save the crawl tree to a JSON file."""
        full_path = os.path.join(folder, f"{filename}_tree.json")

        with open(full_path, "w", encoding="utf-8") as file:
            json.dump(tree, file, ensure_ascii=False, indent=2)

        self.log(f"تم حفظ شجرة JSON: {full_path}")
