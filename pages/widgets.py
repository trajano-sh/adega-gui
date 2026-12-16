"""Componentes de interface reutilizáveis (tabela e mensagens de status)."""
from __future__ import annotations

from tkinter import ttk
from typing import Callable, Iterable, Sequence

import customtkinter as ctk

STATUS_COLORS = {"ok": "#4cc38a", "error": "#ff6b6b", "info": "#9aa0a6"}

# (chave, cabeçalho, largura, alinhamento: "w" | "e" | "center")
Column = tuple[str, str, int, str]
# (id da linha, valores, tag: "low" | "warn" | None)
Row = tuple["str | int", Sequence[str], "str | None"]

_style_ready = False


def show_status(label: ctk.CTkLabel, text: str, kind: str = "info") -> None:
    label.configure(text=text, text_color=STATUS_COLORS[kind])


def _setup_tree_style() -> None:
    global _style_ready
    if _style_ready:
        return
    style = ttk.Style()
    style.theme_use("clam")
    style.configure(
        "Adega.Treeview",
        background="#2b2b2b",
        foreground="#dce4ee",
        fieldbackground="#2b2b2b",
        borderwidth=0,
        rowheight=30,
        font=("Segoe UI", 11),
    )
    style.configure(
        "Adega.Treeview.Heading",
        background="#1f538d",
        foreground="white",
        relief="flat",
        font=("Segoe UI", 11, "bold"),
    )
    style.map(
        "Adega.Treeview",
        background=[("selected", "#1f6aa5")],
        foreground=[("selected", "white")],
    )
    style.map("Adega.Treeview.Heading", background=[("active", "#144870")])
    _style_ready = True


class DataTable(ctk.CTkFrame):
    """Tabela com barra de rolagem, seleção única e cores por linha."""

    def __init__(self, master, columns: Sequence[Column], height: int = 10):
        super().__init__(master, fg_color="transparent")
        _setup_tree_style()
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            self,
            columns=[c[0] for c in columns],
            show="headings",
            style="Adega.Treeview",
            selectmode="browse",
            height=height,
        )
        for key, heading, width, anchor in columns:
            self.tree.heading(key, text=heading, anchor=anchor)
            self.tree.column(key, width=width, minwidth=50, anchor=anchor)
        self.tree.tag_configure("low", foreground="#ff6b6b")
        self.tree.tag_configure("warn", foreground="#f5b942")

        scrollbar = ctk.CTkScrollbar(self, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

    def set_rows(self, rows: Iterable[Row]) -> None:
        previous = self.selected_iid()
        self.tree.delete(*self.tree.get_children())
        for iid, values, tag in rows:
            self.tree.insert(
                "", "end", iid=str(iid), values=list(values), tags=(tag,) if tag else ()
            )
        if previous is not None and self.tree.exists(previous):
            self.tree.selection_set(previous)

    def clear(self) -> None:
        self.tree.delete(*self.tree.get_children())

    def selected_iid(self) -> str | None:
        selection = self.tree.selection()
        return selection[0] if selection else None

    def on_select(self, callback: Callable[[], None]) -> None:
        self.tree.bind("<<TreeviewSelect>>", lambda _e: callback())

    def on_double_click(self, callback: Callable[[], None]) -> None:
        def handler(event):
            if self.tree.identify_row(event.y):
                callback()

        self.tree.bind("<Double-1>", handler)
