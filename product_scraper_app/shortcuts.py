"""
Editing-shortcut mixin that makes copy, paste, cut, select-all, undo, and redo work across Tkinter widgets.

This module was extracted from the original monolithic ProductScraperApp class.
It intentionally keeps method names and behavior stable so the public GUI flow
remains compatible while the codebase becomes easier to maintain and test.
"""

from .dependencies import *


class ShortcutMixin:
    """
    Editing-shortcut mixin that makes copy, paste, cut, select-all, undo, and redo work across Tkinter widgets.

    The mixin expects to be combined by :class:`product_scraper_app.app.ProductScraperApp`,
    which provides shared Tkinter variables, runtime flags, and cross-mixin methods.
    """


    def setup_global_keyboard_shortcuts(self):
        """Install global fallback editing shortcuts for all editable widgets in the application."""
        shortcuts = {
            "<Control-a>": self.global_select_all,
            "<Control-A>": self.global_select_all,
            "<Control-c>": self.global_copy,
            "<Control-C>": self.global_copy,
            "<Control-v>": self.global_paste,
            "<Control-V>": self.global_paste,
            "<Control-x>": self.global_cut,
            "<Control-X>": self.global_cut,
            "<Control-z>": self.global_undo,
            "<Control-Z>": self.global_undo,
            "<Control-y>": self.global_redo,
            "<Control-Y>": self.global_redo,
            "<Delete>": self.global_delete,
            "<BackSpace>": self.global_backspace,
        }

        for key, func in shortcuts.items():
            self.root.bind_all(key, func, add="+")

    def enable_clipboard_shortcuts(self, widget):
        """Attach right-click context menu and reliable keyboard editing shortcuts to an editable widget."""
        widget.bind("<Button-3>", lambda e: self.show_context_menu(e, widget))
        widget.bind("<Control-Button-1>", lambda e: self.show_context_menu(e, widget))

    def get_focused_editable_widget(self):
        """Return the currently focused widget if it is editable; otherwise return None."""
        widget = self.root.focus_get()
        if isinstance(widget, (tk.Entry, tk.Text, tk.Spinbox)):
            return widget
        return None

    def is_text_widget(self, widget):
        """Return whether the widget is a Tk Text widget."""
        return isinstance(widget, tk.Text)

    def is_entry_widget(self, widget):
        """Return whether the widget behaves like a single-line entry widget."""
        return isinstance(widget, (tk.Entry, tk.Spinbox))

    def global_select_all(self, event=None):
        """Select all text in the focused editable widget."""
        widget = self.get_focused_editable_widget()
        if not widget:
            return None

        try:
            if self.is_text_widget(widget):
                widget.tag_add(tk.SEL, "1.0", "end-1c")
                widget.mark_set(tk.INSERT, "end-1c")
                widget.see(tk.INSERT)
            else:
                widget.select_range(0, tk.END)
                widget.icursor(tk.END)
        except tk.TclError:
            pass

        return "break"

    def global_copy(self, event=None):
        """Copy selected text from the focused editable widget to the clipboard."""
        widget = self.get_focused_editable_widget()
        if not widget:
            return None

        try:
            selected = widget.selection_get()
            self.root.clipboard_clear()
            self.root.clipboard_append(selected)
        except tk.TclError:
            pass

        return "break"

    def global_cut(self, event=None):
        """Cut selected text from the focused editable widget into the clipboard."""
        widget = self.get_focused_editable_widget()
        if not widget:
            return None

        try:
            selected = widget.selection_get()
            self.root.clipboard_clear()
            self.root.clipboard_append(selected)

            if self.is_text_widget(widget):
                widget.delete(tk.SEL_FIRST, tk.SEL_LAST)
            else:
                widget.delete(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            pass

        return "break"

    def global_paste(self, event=None):
        """Paste clipboard text into the focused editable widget."""
        widget = self.get_focused_editable_widget()
        if not widget:
            return None

        try:
            text = self.root.clipboard_get()

            try:
                if self.is_text_widget(widget):
                    widget.delete(tk.SEL_FIRST, tk.SEL_LAST)
                else:
                    widget.delete(tk.SEL_FIRST, tk.SEL_LAST)
            except tk.TclError:
                pass

            widget.insert(tk.INSERT, text)
        except tk.TclError:
            pass

        return "break"

    def global_delete(self, event=None):
        """Delete the selected text from the focused editable widget."""
        widget = self.get_focused_editable_widget()
        if not widget:
            return None

        try:
            if self.is_text_widget(widget):
                widget.delete(tk.SEL_FIRST, tk.SEL_LAST)
                return "break"
            widget.delete(tk.SEL_FIRST, tk.SEL_LAST)
            return "break"
        except tk.TclError:
            return None

    def global_backspace(self, event=None):
        """Allow the default backspace behavior to continue unchanged."""
        return None

    def global_undo(self, event=None):
        """Undo the most recent edit in the focused editable widget."""
        widget = self.get_focused_editable_widget()
        if not widget:
            return None
        try:
            widget.event_generate("<<Undo>>")
        except tk.TclError:
            pass
        return "break"

    def global_redo(self, event=None):
        """Redo the most recently undone edit in the focused editable widget."""
        widget = self.get_focused_editable_widget()
        if not widget:
            return None
        try:
            widget.event_generate("<<Redo>>")
        except tk.TclError:
            pass
        return "break"

    def show_context_menu(self, event, widget):
        """Show the right-click context menu for text editing actions."""
        try:
            widget.focus_set()
        except tk.TclError:
            pass

        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="تحديد الكل", command=lambda: self.global_select_all())
        menu.add_separator()
        menu.add_command(label="نسخ", command=lambda: self.global_copy())
        menu.add_command(label="لصق", command=lambda: self.global_paste())
        menu.add_command(label="قص", command=lambda: self.global_cut())
        menu.tk_popup(event.x_root, event.y_root)
