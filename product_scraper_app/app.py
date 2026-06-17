"""
Application composition module.

The real application class is assembled here from focused mixins. This keeps the
runtime identity `ProductScraperApp` while separating UI, shortcuts, common
utilities, LLM integration, Product Mode, Live Web Searcher, and Link Collector
logic into independently maintainable modules.
"""

from .dependencies import *
from .ui import UIMixin
from .shortcuts import ShortcutMixin
from .common import CommonMixin
from .llm import LLMMixin
from .product_mode import ProductModeMixin
from .live_search import LiveSearchMixin
from .link_collector import LinkCollectorMixin


class ProductScraperApp(
    UIMixin,
    ShortcutMixin,
    CommonMixin,
    LLMMixin,
    ProductModeMixin,
    LiveSearchMixin,
    LinkCollectorMixin,
):
    """
    Tkinter desktop application for product extraction, site link collection,
    Live Web Searcher sessions, and centralized local/cloud LLM settings.

    The class is intentionally composed from mixins to preserve the original
    method names and cross-mode behavior while making the codebase modular.
    """


    def __init__(self, root):
        """Initialize the Tkinter application state, shared settings, runtime caches, and build the full user interface."""
        self.root = root
        self.root.title("أداة استخراج المنتجات وجمع روابط المواقع")
        # واجهة أكبر، قابلة للتكبير، وتحاول البدء بوضع ملء الشاشة
        self.root.geometry("1400x950")
        self.root.minsize(1280, 850)
        self.root.resizable(True, True)
        try:
            self.root.state("zoomed")
        except tk.TclError:
            try:
                self.root.attributes("-zoomed", True)
            except tk.TclError:
                pass

        self.output_folder = tk.StringVar(value=os.getcwd())

        # إعدادات وضع المنتجات
        self.product_extract_mode = tk.StringVar(value="selector")
        self.save_csv = tk.BooleanVar(value=True)
        self.save_txt = tk.BooleanVar(value=True)
        self.headless = tk.BooleanVar(value=False)

        # إعدادات وضع جمع الروابط
        self.links_headless = tk.BooleanVar(value=True)
        self.collect_header = tk.BooleanVar(value=True)
        self.collect_footer = tk.BooleanVar(value=True)
        self.collect_body = tk.BooleanVar(value=True)
        self.same_domain_only = tk.BooleanVar(value=True)
        self.include_query_params = tk.BooleanVar(value=False)
        self.save_links_csv = tk.BooleanVar(value=True)
        self.save_links_txt = tk.BooleanVar(value=True)
        self.save_links_json = tk.BooleanVar(value=True)
        self.tree_mode = tk.BooleanVar(value=False)

        # إعدادات تصنيف الروابط بالذكاء الاصطناعي المحلي Ollama
        self.use_ollama_ai = tk.BooleanVar(value=True)
        self.ollama_url = tk.StringVar(value="http://localhost:11434")
        self.ollama_model = tk.StringVar(value="qwen2.5-coder:7b")
        self.ollama_batch_size = tk.StringVar(value="10")
        self.ollama_timeout = tk.StringVar(value="90")

        self.stop_requested = False
        self.force_stop_requested = False
        self.current_driver = None

        # آخر نتائج مكتملة، تستخدم في الإيقاف الإجباري والحفظ الجزئي
        self.last_link_results = []
        self.last_link_tree = None
        self.last_link_filename = None
        self.last_link_folder = None
        self.last_product_results = []
        self.last_product_filename = None
        self.last_product_folder = None

        # تخفيف ضغط اللوج على واجهة Tkinter
        self._log_buffer = []
        self._log_flush_scheduled = False

        self.build_ui()
        self.setup_global_keyboard_shortcuts()


def run_app():
    """
    Create the Tk root window, instantiate the application, and start the
    Tkinter event loop.
    """
    root = tk.Tk()
    ProductScraperApp(root)
    root.mainloop()
