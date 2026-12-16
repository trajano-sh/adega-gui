"""Tela de relatório de vendas do dia."""
from __future__ import annotations

import sqlite3

import customtkinter as ctk

import db
from pages.base import BasePage
from pages.widgets import DataTable, show_status
from utils import fmt_money, iso_to_br, parse_date, today_br


class RelatoriosPage(BasePage):
    title = "Relatório de vendas"

    def __init__(self, master, con: sqlite3.Connection):
        super().__init__(master, con)
        self._build()

    def _build(self) -> None:
        body = self.body
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(3, weight=1)

        controls = ctk.CTkFrame(body, fg_color="transparent")
        controls.grid(row=0, column=0, sticky="ew")
        ctk.CTkLabel(controls, text="Data").pack(side="left", padx=(0, 8))
        self.date_entry = ctk.CTkEntry(controls, width=170, height=38,
                                       placeholder_text="DD/MM/AAAA")
        self.date_entry.pack(side="left")
        self.date_entry.insert(0, today_br())
        self.date_entry.bind("<Return>", lambda _e: self.generate())
        ctk.CTkButton(controls, text="Gerar relatório", width=140, height=38,
                      command=self.generate).pack(side="left", padx=8)
        ctk.CTkButton(controls, text="Hoje", width=80, height=38, fg_color="gray30",
                      hover_color="gray25", command=self._today).pack(side="left")

        self.status = ctk.CTkLabel(body, text="", anchor="w")
        self.status.grid(row=1, column=0, sticky="w", pady=(8, 8))

        cards = ctk.CTkFrame(body, fg_color="transparent")
        cards.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        for column in range(3):
            cards.grid_columnconfigure(column, weight=1, uniform="cards")
        self.count_value = self._card(cards, 0, "Vendas")
        self.total_value = self._card(cards, 1, "Total vendido")
        self.average_value = self._card(cards, 2, "Ticket médio")

        tables = ctk.CTkFrame(body, fg_color="transparent")
        tables.grid(row=3, column=0, sticky="nsew")
        tables.grid_rowconfigure(1, weight=1)
        for column in range(2):
            tables.grid_columnconfigure(column, weight=1, uniform="tables")

        ctk.CTkLabel(tables, text="Por forma de pagamento", anchor="w",
                     font=ctk.CTkFont(size=15, weight="bold")).grid(row=0, column=0, sticky="w")
        self.payment_table = DataTable(tables, [
            ("method", "Forma", 180, "w"),
            ("count", "Vendas", 80, "e"),
            ("total", "Total", 120, "e"),
        ])
        self.payment_table.grid(row=1, column=0, sticky="nsew", padx=(0, 8))

        ctk.CTkLabel(tables, text="Mais vendidos", anchor="w",
                     font=ctk.CTkFont(size=15, weight="bold")).grid(row=0, column=1, sticky="w",
                                                                    padx=(8, 0))
        self.top_table = DataTable(tables, [
            ("name", "Produto", 220, "w"),
            ("qty", "Qtd", 70, "e"),
            ("total", "Total", 120, "e"),
        ])
        self.top_table.grid(row=1, column=1, sticky="nsew", padx=(8, 0))

    def _card(self, parent, column: int, title: str) -> ctk.CTkLabel:
        frame = ctk.CTkFrame(parent)
        frame.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 12, 0))
        ctk.CTkLabel(frame, text=title, text_color="gray70").pack(anchor="w", padx=16,
                                                                  pady=(12, 0))
        value = ctk.CTkLabel(frame, text="-", font=ctk.CTkFont(size=26, weight="bold"))
        value.pack(anchor="w", padx=16, pady=(0, 12))
        return value

    def on_show(self) -> None:
        self.generate()

    def _today(self) -> None:
        self.date_entry.delete(0, "end")
        self.date_entry.insert(0, today_br())
        self.generate()

    def generate(self) -> None:
        day = parse_date(self.date_entry.get())
        if day is None:
            show_status(self.status, "Data inválida. Use DD/MM/AAAA ou AAAA-MM-DD.", "error")
            return

        count, total = db.sales_summary(self.con, day)
        if count == 0:
            self.count_value.configure(text="0")
            self.total_value.configure(text=fmt_money(0))
            self.average_value.configure(text="-")
            self.payment_table.clear()
            self.top_table.clear()
            show_status(self.status, f"Nenhuma venda em {iso_to_br(day)}.", "info")
            return

        self.count_value.configure(text=str(count))
        self.total_value.configure(text=fmt_money(total))
        self.average_value.configure(text=fmt_money(total // count))
        self.payment_table.set_rows([
            (method, (method, qty, fmt_money(subtotal)), None)
            for method, qty, subtotal in db.sales_by_payment(self.con, day)
        ])
        self.top_table.set_rows([
            (index, (name, qty, fmt_money(subtotal)), None)
            for index, (name, qty, subtotal) in enumerate(db.top_products(self.con, day))
        ])
        show_status(self.status, f"Relatório de {iso_to_br(day)}", "info")
