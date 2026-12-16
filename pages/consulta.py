"""Tela de consulta rápida (modo bipador): bipa o código e vê os dados do produto."""
from __future__ import annotations

import sqlite3

import customtkinter as ctk

import db
from pages.base import BasePage
from pages.widgets import STATUS_COLORS, show_status
from utils import fmt_money

DETAIL_ROWS = ("Código de barras", "Preço", "Preço avulso", "Estoque", "Estoque mínimo",
               "Valor em estoque")


class ConsultaPage(BasePage):
    title = "Consulta de produto (bipador)"

    def __init__(self, master, con: sqlite3.Connection):
        super().__init__(master, con)
        self._build()

    def _build(self) -> None:
        body = self.body
        body.grid_columnconfigure(0, weight=1)

        self.entry = ctk.CTkEntry(
            body, height=48, font=ctk.CTkFont(size=16),
            placeholder_text="Bipe o código de barras e pressione Enter",
        )
        self.entry.grid(row=0, column=0, sticky="ew")
        self.entry.bind("<Return>", self._on_code)

        self.status = ctk.CTkLabel(body, text="", anchor="w")
        self.status.grid(row=1, column=0, sticky="w", pady=(8, 0))

        self.card = ctk.CTkFrame(body)
        self.card.grid(row=2, column=0, sticky="ew", pady=(14, 0))
        self.card.grid_columnconfigure(1, weight=1)
        self.name_label = ctk.CTkLabel(self.card, text="", anchor="w",
                                       font=ctk.CTkFont(size=28, weight="bold"))
        self.name_label.grid(row=0, column=0, columnspan=2, sticky="w", padx=20, pady=(18, 10))

        self.values: dict[str, ctk.CTkLabel] = {}
        for index, label in enumerate(DETAIL_ROWS, start=1):
            ctk.CTkLabel(self.card, text=label, text_color=STATUS_COLORS["info"],
                         anchor="w", width=170).grid(row=index, column=0, sticky="w",
                                                     padx=(20, 8), pady=3)
            value = ctk.CTkLabel(self.card, text="", anchor="w", font=ctk.CTkFont(size=16))
            value.grid(row=index, column=1, sticky="w", pady=3)
            self.values[label] = value
        ctk.CTkLabel(self.card, text="").grid(row=len(DETAIL_ROWS) + 1, column=0, pady=4)
        self.card.grid_remove()  # só aparece depois da primeira consulta

    def on_show(self) -> None:
        self.after(100, self.entry.focus_set)

    def _on_code(self, _event=None) -> None:
        code = self.entry.get().strip()
        if not code:
            return
        self.entry.delete(0, "end")

        product = db.get_product_by_code(self.con, code)
        if product is None:
            self.card.grid_remove()
            show_status(self.status, f"[{code}] não encontrado.", "error")
            return

        self.name_label.configure(text=product.name)
        self.values["Código de barras"].configure(text=product.code)
        self.values["Preço"].configure(text=fmt_money(product.price_cents))
        self.values["Preço avulso"].configure(
            text=fmt_money(product.unit_price_cents) if product.unit_price_cents is not None
            else "-")
        stock_text = str(product.quantity) + ("  (estoque baixo)" if product.is_low else "")
        self.values["Estoque"].configure(
            text=stock_text,
            text_color=STATUS_COLORS["error"] if product.is_low else ("gray10", "gray90"))
        self.values["Estoque mínimo"].configure(text=str(product.min_stock))
        self.values["Valor em estoque"].configure(text=fmt_money(product.stock_value_cents))
        self.card.grid()
        show_status(self.status, "", "info")
