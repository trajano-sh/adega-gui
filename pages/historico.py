"""Tela de histórico: últimas vendas e os itens de cada uma."""
from __future__ import annotations

import sqlite3

import customtkinter as ctk

import db
from pages.base import BasePage
from pages.widgets import STATUS_COLORS, DataTable
from utils import fmt_datetime, fmt_money


class HistoricoPage(BasePage):
    title = "Histórico de vendas"
    LIMIT = 50

    def __init__(self, master, con: sqlite3.Connection):
        super().__init__(master, con)
        self._build()

    def _build(self) -> None:
        body = self.body
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=1)
        body.grid_rowconfigure(3, weight=1)

        header = ctk.CTkFrame(body, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(header, text=f"Últimas {self.LIMIT} vendas",
                     font=ctk.CTkFont(size=15, weight="bold")).pack(side="left")
        ctk.CTkButton(header, text="Atualizar", width=100, height=34, fg_color="gray30",
                      hover_color="gray25", command=self.refresh).pack(side="right")

        self.sales_table = DataTable(body, [
            ("id", "ID", 70, "center"),
            ("when", "Data/hora", 180, "w"),
            ("total", "Total", 130, "e"),
            ("method", "Pagamento", 170, "w"),
        ], height=7)
        self.sales_table.grid(row=1, column=0, sticky="nsew")
        self.sales_table.on_select(self._load_items)

        self.items_title = ctk.CTkLabel(body, text="", anchor="w",
                                        font=ctk.CTkFont(size=15, weight="bold"))
        self.items_title.grid(row=2, column=0, sticky="w", pady=(14, 8))

        self.items_table = DataTable(body, [
            ("code", "Código", 140, "w"),
            ("name", "Produto", 320, "w"),
            ("price", "Preço un.", 110, "e"),
            ("qty", "Qtd", 60, "e"),
            ("subtotal", "Subtotal", 120, "e"),
        ], height=6)
        self.items_table.grid(row=3, column=0, sticky="nsew")

        self.summary = ctk.CTkLabel(body, text="", anchor="w", text_color=STATUS_COLORS["info"])
        self.summary.grid(row=4, column=0, sticky="w", pady=(10, 0))

    def on_show(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        sales = db.recent_sales(self.con, self.LIMIT)
        self.sales_table.set_rows([
            (sale_id, (sale_id, fmt_datetime(created_at), fmt_money(total), method), None)
            for sale_id, created_at, total, method in sales
        ])
        self._load_items()

    def _load_items(self) -> None:
        iid = self.sales_table.selected_iid()
        sale = db.get_sale(self.con, int(iid)) if iid is not None else None
        if sale is None:
            self.items_table.clear()
            self.items_title.configure(text="Selecione uma venda para ver os itens.")
            self.summary.configure(text="")
            return

        created_at, total, method, paid, change = sale
        self.items_title.configure(text=f"Venda #{iid} - {fmt_datetime(created_at)}")
        self.items_table.set_rows([
            (index, (code, name, fmt_money(price), qty, fmt_money(subtotal)), None)
            for index, (code, name, price, qty, subtotal)
            in enumerate(db.sale_items(self.con, int(iid)))
        ])
        self.summary.configure(
            text=f"Total: {fmt_money(total)} | {method} | Pago: {fmt_money(paid)} | "
                 f"Troco: {fmt_money(change)}"
        )
