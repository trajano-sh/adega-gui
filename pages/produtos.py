"""Tela de produtos: lista, busca, cadastro, edição, reposição e exclusão."""
from __future__ import annotations

import sqlite3
from tkinter import messagebox

import customtkinter as ctk

import db
from pages.base import BasePage
from pages.dialogs import ProductDialog, ask_quantity
from pages.widgets import STATUS_COLORS, DataTable
from utils import fmt_money


class ProdutosPage(BasePage):
    title = "Produtos"

    def __init__(self, master, con: sqlite3.Connection):
        super().__init__(master, con)
        self._build()

    def _build(self) -> None:
        body = self.body
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=1)

        toolbar = ctk.CTkFrame(body, fg_color="transparent")
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.search = ctk.CTkEntry(toolbar, width=340, height=38,
                                   placeholder_text="Buscar por nome ou código de barras...")
        self.search.pack(side="left")
        self.search.bind("<KeyRelease>", lambda _e: self.refresh())

        ctk.CTkButton(toolbar, text="Excluir", width=90, height=38, fg_color="#8b2e2e",
                      hover_color="#6e2424", command=self._delete).pack(side="right")
        ctk.CTkButton(toolbar, text="Repor estoque", width=130, height=38,
                      command=self._restock).pack(side="right", padx=8)
        ctk.CTkButton(toolbar, text="Editar", width=90, height=38,
                      command=self._edit).pack(side="right")
        ctk.CTkButton(toolbar, text="Novo produto", width=130, height=38, fg_color="#2e8b57",
                      hover_color="#25704a", command=self._new).pack(side="right", padx=8)

        self.table = DataTable(body, [
            ("id", "ID", 60, "center"),
            ("code", "Código de barras", 150, "w"),
            ("name", "Nome", 280, "w"),
            ("price", "Preço", 100, "e"),
            ("unit", "Preço avulso", 110, "e"),
            ("qty", "Qtd", 70, "e"),
            ("min", "Mín.", 70, "e"),
            ("value", "Valor em estoque", 140, "e"),
        ])
        self.table.grid(row=1, column=0, sticky="nsew")
        self.table.on_double_click(self._edit)

        self.summary = ctk.CTkLabel(body, text="", anchor="w",
                                    text_color=STATUS_COLORS["info"])
        self.summary.grid(row=2, column=0, sticky="w", pady=(10, 0))

    def on_show(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        products = db.list_products(self.con, self.search.get())
        self.table.set_rows([
            (
                p.id,
                (p.id, p.code, p.name, fmt_money(p.price_cents),
                 fmt_money(p.unit_price_cents) if p.unit_price_cents is not None else "-",
                 p.quantity, p.min_stock, fmt_money(p.stock_value_cents)),
                "low" if p.is_low else None,
            )
            for p in products
        ])
        total = sum(p.stock_value_cents for p in products)
        self.summary.configure(
            text=f"{len(products)} produto(s) | Valor total em estoque: {fmt_money(total)}"
        )

    # ----- ações

    def _selected(self) -> db.Product | None:
        root = self.winfo_toplevel()
        iid = self.table.selected_iid()
        if iid is None:
            messagebox.showinfo("Selecione um produto",
                                "Clique em um produto na tabela primeiro.", parent=root)
            return None
        product = db.get_product_by_id(self.con, int(iid))
        if product is None:
            self.refresh()
            messagebox.showerror("Produto não encontrado",
                                 "Esse produto não existe mais.", parent=root)
        return product

    def _new(self) -> None:
        ProductDialog(self, on_save=self._save_new).show()
        self.refresh()

    def _save_new(self, data: dict) -> str | None:
        try:
            db.insert_product(
                self.con, data["code"], data["name"], data["price_cents"],
                data["unit_price_cents"], data["quantity"], data["min_stock"],
            )
        except db.DuplicateCodeError as exc:
            return f"O código de barras '{exc.code}' já existe. Tente outro."
        except (ValueError, sqlite3.Error) as exc:
            return str(exc)
        self.refresh()
        return None

    def _edit(self) -> None:
        product = self._selected()
        if product is None:
            return
        ProductDialog(
            self, product=product,
            on_save=lambda data: self._save_edit(product.id, data),
        ).show()
        self.refresh()

    def _save_edit(self, product_id: int, data: dict) -> str | None:
        try:
            db.update_product(self.con, product_id, data["name"], data["price_cents"],
                              data["unit_price_cents"], data["min_stock"])
        except db.ProductNotFoundError:
            return "Esse produto não existe mais."
        except (ValueError, sqlite3.Error) as exc:
            return str(exc)
        return None

    def _restock(self) -> None:
        product = self._selected()
        if product is None:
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
                                 parent=self.winfo_toplevel())
        self.refresh()

    def _delete(self) -> None:
        product = self._selected()
        if product is None:
            return
        root = self.winfo_toplevel()
        if not messagebox.askyesno(
                "Excluir produto",
                f"Excluir '{product.name}'?\n\nO histórico de vendas é mantido.",
                parent=root, icon="warning"):
            return
        try:
            db.delete_product(self.con, product.id)
        except (db.ProductNotFoundError, sqlite3.Error) as exc:
            messagebox.showerror("Erro ao excluir", str(exc) or "Produto não encontrado.",
                                 parent=root)
        self.refresh()
