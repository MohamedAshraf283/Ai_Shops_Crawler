"""
User-interface construction mixin for all notebook tabs, shared panels, and reusable UI helpers.

This module was extracted from the original monolithic ProductScraperApp class.
It intentionally keeps method names and behavior stable so the public GUI flow
remains compatible while the codebase becomes easier to maintain and test.
"""

from .dependencies import *


class UIMixin:
    """
    User-interface construction mixin for all notebook tabs, shared panels, and reusable UI helpers.

    The mixin expects to be combined by :class:`product_scraper_app.app.ProductScraperApp`,
    which provides shared Tkinter variables, runtime flags, and cross-mixin methods.
    """


    def build_ui(self):
        """Create the root notebook, register all application tabs, and attach the shared log area."""
        title = tk.Label(
            self.root,
            text="أداة استخراج المنتجات وجمع روابط المواقع",
            font=("Arial", 18, "bold")
        )
        title.pack(pady=10)

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=15, pady=5)

        self.product_tab = tk.Frame(self.notebook)
        self.links_tab = tk.Frame(self.notebook)

        self.notebook.add(self.product_tab, text="استخراج روابط المنتجات")
        self.notebook.add(self.links_tab, text="جمع روابط الموقع")

        self.build_product_tab()
        self.build_links_tab()
        self.build_shared_log_area()

    def build_product_tab(self):
        """Build the Product Mode tab, including selector inputs, AI mode selection, save options, and launch controls."""
        frame = tk.Frame(self.product_tab)
        frame.pack(padx=20, pady=15, fill="x")

        tk.Label(frame, text="رابط الكاتيجوري:", anchor="e").pack(fill="x")
        self.url_entry = tk.Entry(frame, font=("Arial", 11))
        self.url_entry.pack(fill="x", pady=5)
        self.url_entry.insert(0, "https://hqtelecomsa.com/ar/Qattan-Offers/c1403322757")
        self.enable_clipboard_shortcuts(self.url_entry)

        mode_frame = tk.LabelFrame(frame, text="طريقة استخراج المنتجات")
        mode_frame.pack(fill="x", pady=10)

        tk.Radiobutton(
            mode_frame,
            text="استخراج بالـ Selectors",
            variable=self.product_extract_mode,
            value="selector"
        ).pack(side="left", padx=10)

        tk.Radiobutton(
            mode_frame,
            text="استخراج ذكي بالـ AI بدون Selectors",
            variable=self.product_extract_mode,
            value="ai"
        ).pack(side="left", padx=10)

        tk.Label(frame, text="CSS Selector الخاص بكونتينر المنتجات:", anchor="e").pack(fill="x")
        self.container_entry = tk.Entry(frame, font=("Arial", 11))
        self.container_entry.pack(fill="x", pady=5)
        self.container_entry.insert(
            0,
            "#main-content > section > div > div > div.products-part > salla-products-list"
        )
        self.enable_clipboard_shortcuts(self.container_entry)

        tk.Label(frame, text="CSS Selector الخاص برابط المنتج:", anchor="e").pack(fill="x")
        self.selector_entry = tk.Entry(frame, font=("Arial", 11))
        self.selector_entry.pack(fill="x", pady=5)
        self.selector_entry.insert(
            0,
            "div.s-product-card-content > div.s-product-card-content-main > h1 > a"
        )
        self.enable_clipboard_shortcuts(self.selector_entry)

        help_text = (
            "ملاحظة:\n"
            "كونتينر المنتجات هو الجزء الذي يحتوي على كروت المنتجات وزر عرض المزيد.\n"
            "وسليكتور المنتج يجب أن يشير إلى عنصر <a> الخاص برابط المنتج فقط."
        )
        tk.Label(frame, text=help_text, justify="right", fg="gray").pack(fill="x", pady=5)

        tk.Label(frame, text="اسم ملف المنتجات بدون الامتداد:", anchor="e").pack(fill="x")
        self.filename_entry = tk.Entry(frame, font=("Arial", 11))
        self.filename_entry.pack(fill="x", pady=5)
        self.filename_entry.insert(0, "products")
        self.enable_clipboard_shortcuts(self.filename_entry)

        self.build_folder_selector(frame)

        options_frame = tk.Frame(frame)
        options_frame.pack(fill="x", pady=10)

        tk.Checkbutton(options_frame, text="حفظ CSV", variable=self.save_csv).pack(side="left", padx=10)
        tk.Checkbutton(options_frame, text="حفظ TXT", variable=self.save_txt).pack(side="left", padx=10)
        tk.Checkbutton(options_frame, text="Headless بدون فتح المتصفح", variable=self.headless).pack(side="left", padx=10)

        buttons = tk.Frame(frame)
        buttons.pack(fill="x", pady=8)

        self.start_button = tk.Button(
            buttons,
            text="بدء استخراج المنتجات",
            font=("Arial", 12, "bold"),
            bg="#2e7d32",
            fg="white",
            command=self.start_product_thread
        )
        self.start_button.pack(side="left", padx=5)

    def build_links_tab(self):
        """Build the Link Collector tab, including crawl settings, section filters, LLM classification controls, and save options."""
        frame = tk.Frame(self.links_tab)
        frame.pack(padx=20, pady=15, fill="x")

        tk.Label(frame, text="رابط الصفحة أو الموقع:", anchor="e").pack(fill="x")
        self.links_url_entry = tk.Entry(frame, font=("Arial", 11))
        self.links_url_entry.pack(fill="x", pady=5)
        self.links_url_entry.insert(0, "https://example.com")
        self.enable_clipboard_shortcuts(self.links_url_entry)

        tk.Label(frame, text="اسم ملف الروابط بدون الامتداد:", anchor="e").pack(fill="x")
        self.links_filename_entry = tk.Entry(frame, font=("Arial", 11))
        self.links_filename_entry.pack(fill="x", pady=5)
        self.links_filename_entry.insert(0, "site_links")
        self.enable_clipboard_shortcuts(self.links_filename_entry)

        limits = tk.Frame(frame)
        limits.pack(fill="x", pady=5)

        tk.Label(limits, text="أقصى عمق للشجرة:", anchor="e").pack(side="left", padx=5)
        self.max_depth_spin = tk.Spinbox(limits, from_=0, to=10, width=8)
        self.max_depth_spin.pack(side="left", padx=5)
        self.max_depth_spin.delete(0, tk.END)
        self.max_depth_spin.insert(0, "2")
        self.enable_clipboard_shortcuts(self.max_depth_spin)

        tk.Label(limits, text="أقصى عدد صفحات:", anchor="e").pack(side="left", padx=5)
        self.max_pages_spin = tk.Spinbox(limits, from_=1, to=100000, width=10)
        self.max_pages_spin.pack(side="left", padx=5)
        self.max_pages_spin.delete(0, tk.END)
        self.max_pages_spin.insert(0, "100")
        self.enable_clipboard_shortcuts(self.max_pages_spin)

        tk.Label(limits, text="انتظار بعد فتح كل صفحة بالثواني:", anchor="e").pack(side="left", padx=5)
        self.page_wait_spin = tk.Spinbox(limits, from_=0, to=30, width=8)
        self.page_wait_spin.pack(side="left", padx=5)
        self.page_wait_spin.delete(0, tk.END)
        self.page_wait_spin.insert(0, "0")
        self.enable_clipboard_shortcuts(self.page_wait_spin)

        sections_box = tk.LabelFrame(frame, text="نطاق السحب من الصفحة")
        sections_box.pack(fill="x", pady=10)

        tk.Checkbutton(sections_box, text="Header", variable=self.collect_header).pack(side="left", padx=15, pady=8)
        tk.Checkbutton(sections_box, text="Footer", variable=self.collect_footer).pack(side="left", padx=15, pady=8)
        tk.Checkbutton(sections_box, text="Body/Main", variable=self.collect_body).pack(side="left", padx=15, pady=8)

        options_box = tk.LabelFrame(frame, text="إعدادات جمع الروابط")
        options_box.pack(fill="x", pady=10)

        tk.Checkbutton(options_box, text="وضع الشجرة التسلسلية Nested Crawl", variable=self.tree_mode).pack(side="left", padx=10, pady=8)
        tk.Checkbutton(options_box, text="روابط نفس الدومين فقط", variable=self.same_domain_only).pack(side="left", padx=10, pady=8)
        tk.Checkbutton(options_box, text="الاحتفاظ بـ Query Params", variable=self.include_query_params).pack(side="left", padx=10, pady=8)
        tk.Checkbutton(options_box, text="Headless", variable=self.links_headless).pack(side="left", padx=10, pady=8)

        ai_box = tk.LabelFrame(frame, text="تصنيف الروابط بالذكاء الاصطناعي المحلي Ollama")
        ai_box.pack(fill="x", pady=10)

        tk.Checkbutton(
            ai_box,
            text="تفعيل تصنيف AI لكل الروابط",
            variable=self.use_ollama_ai
        ).pack(side="left", padx=10, pady=8)

        tk.Label(ai_box, text="Ollama URL:").pack(side="left", padx=5)
        self.ollama_url_entry = tk.Entry(ai_box, textvariable=self.ollama_url, width=24)
        self.ollama_url_entry.pack(side="left", padx=5)
        self.enable_clipboard_shortcuts(self.ollama_url_entry)

        tk.Label(ai_box, text="Model:").pack(side="left", padx=5)
        self.ollama_model_entry = tk.Entry(ai_box, textvariable=self.ollama_model, width=22)
        self.ollama_model_entry.pack(side="left", padx=5)
        self.enable_clipboard_shortcuts(self.ollama_model_entry)

        tk.Label(ai_box, text="Batch:").pack(side="left", padx=5)
        self.ollama_batch_entry = tk.Entry(ai_box, textvariable=self.ollama_batch_size, width=5)
        self.ollama_batch_entry.pack(side="left", padx=5)
        self.enable_clipboard_shortcuts(self.ollama_batch_entry)

        tk.Label(ai_box, text="Timeout:").pack(side="left", padx=5)
        self.ollama_timeout_entry = tk.Entry(ai_box, textvariable=self.ollama_timeout, width=5)
        self.ollama_timeout_entry.pack(side="left", padx=5)
        self.enable_clipboard_shortcuts(self.ollama_timeout_entry)

        save_box = tk.LabelFrame(frame, text="أنواع الحفظ")
        save_box.pack(fill="x", pady=10)

        tk.Checkbutton(save_box, text="CSV", variable=self.save_links_csv).pack(side="left", padx=15, pady=8)
        tk.Checkbutton(save_box, text="TXT", variable=self.save_links_txt).pack(side="left", padx=15, pady=8)
        tk.Checkbutton(save_box, text="JSON للشجرة", variable=self.save_links_json).pack(side="left", padx=15, pady=8)

        self.build_folder_selector(frame)

        help_text = (
            "شرح الوضع:\n"
            "- بدون وضع الشجرة: يتم جمع كل روابط الصفحة المرسلة فقط حسب Header/Footer/Body.\n"
            "- مع وضع الشجرة: يتم فتح الروابط الداخلية تباعًا، وكل رابط يسحب ما بداخله حتى العمق المحدد.\n"
            "- تم وضع حد أقصى للصفحات والعمق لمنع الدوران اللامتناهي.\n"
            "- تصنيف Ollama يصنف كل رابط بعد جمعه، مع قواعد احتياطية عند فشل الرد."
        )
        tk.Label(frame, text=help_text, justify="right", fg="gray").pack(fill="x", pady=5)

        buttons = tk.Frame(frame)
        buttons.pack(fill="x", pady=8)

        self.start_links_button = tk.Button(
            buttons,
            text="بدء جمع الروابط",
            font=("Arial", 12, "bold"),
            bg="#1565c0",
            fg="white",
            command=self.start_links_thread
        )
        self.start_links_button.pack(side="left", padx=5)

        self.stop_button = tk.Button(
            buttons,
            text="إيقاف",
            font=("Arial", 12, "bold"),
            bg="#b71c1c",
            fg="white",
            command=self.request_stop,
            state="disabled"
        )
        self.stop_button.pack(side="left", padx=5)

        self.force_stop_button = tk.Button(
            buttons,
            text="إيقاف إجباري + حفظ",
            font=("Arial", 12, "bold"),
            bg="#4a148c",
            fg="white",
            command=self.request_force_stop,
            state="disabled"
        )
        self.force_stop_button.pack(side="left", padx=5)

    def build_folder_selector(self, parent):
        """Create the shared output folder selector used by all modes."""
        folder_frame = tk.Frame(parent)
        folder_frame.pack(fill="x", pady=8)

        self.folder_entry = tk.Entry(
            folder_frame,
            textvariable=self.output_folder,
            font=("Arial", 10)
        )
        self.folder_entry.pack(side="left", fill="x", expand=True)
        self.enable_clipboard_shortcuts(self.folder_entry)

        tk.Button(
            folder_frame,
            text="اختيار مجلد الحفظ",
            command=self.choose_folder
        ).pack(side="right", padx=5)

    def build_shared_log_area(self):
        """Create the shared log panel used to display buffered runtime messages from all modes."""
        log_frame = tk.Frame(self.root)
        log_frame.pack(fill="both", padx=15, pady=10)

        tk.Label(log_frame, text="سجل التشغيل:", anchor="e").pack(fill="x")

        self.log_box = tk.Text(log_frame, height=16, font=("Consolas", 10), wrap="word")
        self.log_box.pack(side="left", fill="both", expand=True)

        scrollbar = tk.Scrollbar(log_frame, command=self.log_box.yview)
        scrollbar.pack(side="right", fill="y")
        self.log_box.config(yscrollcommand=scrollbar.set)

        self.enable_clipboard_shortcuts(self.log_box)
