"""Tela de estoque baixo: produtos no mínimo (ou abaixo) com reposição rápida."""
from __future__ import annotations

import sqlite3
from tkinter import messagebox

import customtkinter as ctk

import db
from pages.base import BasePage
from pages.dialogs import ask_quantity
from pages.widgets import STATUS_COLORS, DataTable


class EstoquePage(BasePage):
    title = "Estoque baixo"

    def __init__(self, master, con: sqlite3.Connection):
        super().__init__(master, con)
        self._build()

    def _build(self) -> None:
        body = self.body
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=1)

        toolbar = ctk.CTkFrame(body, fg_color="transparent")
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ctk.CTkButton(toolbar, text="Repor estoque", width=140, height=38,
                      command=self._restock).pack(side="left")
        ctk.CTkButton(toolbar, text="Atualizar lista", width=130, height=38, fg_color="gray30",
                      hover_color="gray25", command=self.refresh).pack(side="left", padx=8)

        self.table = DataTable(body, [
            ("id", "ID", 60, "center"),
            ("code", "Código de barras", 160, "w"),
            ("name", "Nome", 340, "w"),
            ("qty", "Qtd", 80, "e"),
            ("min", "Estoque mínimo", 130, "e"),
        ])
        self.table.grid(row=1, column=0, sticky="nsew")
        self.table.on_double_click(self._restock)

        self.summary = ctk.CTkLabel(body, text="", anchor="w", text_color=STATUS_COLORS["info"])
        self.summary.grid(row=2, column=0, sticky="w", pady=(10, 0))

    def on_show(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        products = db.low_stock_products(self.con)
        self.table.set_rows([
            (p.id, (p.id, p.code, p.name, p.quantity, p.min_stock),
             "low" if p.quantity == 0 else "warn")
            for p in products
        ])
        if products:
            self.summary.configure(text=f"{len(products)} produto(s) com estoque baixo.")
        else:
            self.summary.configure(text="Nenhum produto com estoque baixo.")

    def _restock(self) -> None:
        root = self.winfo_toplevel()
        iid = self.table.selected_iid()
        if iid is None:
            messagebox.showinfo("Selecione um produto",
                                "Clique em um produto na tabela primeiro.", parent=root)
            return
        product = db.get_product_by_id(self.con, int(iid))
        if product is None:
            self.refresh()
            return
        amount = ask_quantity(
            self, "Repor estoque",
            f"Quantas unidades deseja adicionar a '{product.name}'?\nEstoque atual: {product.quantity}",
        )
        if amount is None:
            return
        try:
            db.add_stock(self.con, product.id, amount)
        except (db.ProductNotFoundError, ValueError, sqlite3.Error) as exc:
            messagebox.showerror("Erro ao atualizar o estoque", str(exc) or "Produto não encontrado.",
                                 parent=root)
        self.refresh()
