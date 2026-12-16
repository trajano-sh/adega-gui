"""Tela de checkout: leitor de código de barras, carrinho e pagamento."""
from __future__ import annotations

import sqlite3
from tkinter import messagebox

import customtkinter as ctk

import db
from pages.base import BasePage
from pages.dialogs import PaymentDialog
from pages.widgets import STATUS_COLORS, DataTable, show_status
from utils import fmt_money, parse_int


class CheckoutPage(BasePage):
    title = "Checkout"

    def __init__(self, master, con: sqlite3.Connection):
        super().__init__(master, con)
        self.cart: list[db.CartItem] = []
        self._build()
        self._refresh()
        self.winfo_toplevel().bind("<F10>", self._on_f10, add="+")

    # ----- montagem

    def _build(self) -> None:
        body = self.body
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(2, weight=1)

        bar = ctk.CTkFrame(body, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_columnconfigure(0, weight=1)
        self.code_entry = ctk.CTkEntry(
            bar, height=44, font=ctk.CTkFont(size=16),
            placeholder_text="Bipe o código de barras e pressione Enter",
        )
        self.code_entry.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        self.code_entry.bind("<Return>", self._on_code)
        ctk.CTkLabel(bar, text="Qtd").grid(row=0, column=1, padx=(0, 6))
        self.qty_entry = ctk.CTkEntry(bar, width=70, height=44, justify="center",
                                      font=ctk.CTkFont(size=16))
        self.qty_entry.grid(row=0, column=2)
        self.qty_entry.insert(0, "1")
        self.qty_entry.bind("<Return>", self._on_code)

        self.status = ctk.CTkLabel(body, text="", anchor="w")
        self.status.grid(row=1, column=0, sticky="w", pady=(8, 8))

        self.table = DataTable(body, [
            ("code", "Código", 130, "w"),
            ("name", "Produto", 320, "w"),
            ("price", "Preço un.", 110, "e"),
            ("qty", "Qtd", 60, "e"),
            ("subtotal", "Subtotal", 120, "e"),
        ])
        self.table.grid(row=2, column=0, sticky="nsew")

        actions = ctk.CTkFrame(body, fg_color="transparent")
        actions.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        ctk.CTkButton(actions, text="Remover item selecionado", width=210, fg_color="gray30",
                      hover_color="gray25", command=self._remove_selected).pack(side="left")
        ctk.CTkLabel(actions, text="F10 = finalizar venda",
                     text_color=STATUS_COLORS["info"]).pack(side="right")

        panel = ctk.CTkFrame(body, width=300)
        panel.grid(row=0, column=1, rowspan=4, sticky="ns", padx=(16, 0))
        panel.pack_propagate(False)
        ctk.CTkLabel(panel, text="TOTAL DA VENDA", text_color=STATUS_COLORS["info"]).pack(
            pady=(28, 0))
        self.total_label = ctk.CTkLabel(
            panel, text=fmt_money(0), font=ctk.CTkFont(size=38, weight="bold"),
            text_color=STATUS_COLORS["ok"])
        self.total_label.pack(pady=(4, 0))
        self.count_label = ctk.CTkLabel(panel, text="", text_color=STATUS_COLORS["info"])
        self.count_label.pack(pady=(4, 0))
        self.finalize_button = ctk.CTkButton(
            panel, text="Finalizar venda", height=56, font=ctk.CTkFont(size=16, weight="bold"),
            fg_color="#2e8b57", hover_color="#25704a", command=self._finalize)
        self.finalize_button.pack(fill="x", padx=20, pady=(36, 10))
        ctk.CTkButton(panel, text="Cancelar venda", height=38, fg_color="#8b2e2e",
                      hover_color="#6e2424", command=self._cancel_sale).pack(fill="x", padx=20)

    def on_show(self) -> None:
        self.after(100, self.code_entry.focus_set)

    # ----- carrinho

    def _refresh(self) -> None:
        rows = [
            (index, (item.code, item.name, fmt_money(item.price_cents), str(item.quantity),
                     fmt_money(item.subtotal_cents)), None)
            for index, item in enumerate(self.cart)
        ]
        self.table.set_rows(rows)
        total = sum(item.subtotal_cents for item in self.cart)
        pieces = sum(item.quantity for item in self.cart)
        self.total_label.configure(text=fmt_money(total))
        self.count_label.configure(text=f"{pieces} unidade(s) no carrinho" if pieces else "")
        self.finalize_button.configure(state="normal" if self.cart else "disabled")

    def _add_item(self, product: db.Product, price_cents: int, name: str, qty: int) -> None:
        for item in self.cart:
            if (item.product_id, item.price_cents, item.name) == (product.id, price_cents, name):
                item.quantity += qty
                return
        self.cart.append(db.CartItem(product.id, product.code, name, price_cents, qty))

    def _on_code(self, _event=None) -> None:
        code = self.code_entry.get().strip()
        if not code:
            self.code_entry.focus_set()
            return
        self.code_entry.delete(0, "end")

        product = db.get_product_by_code(self.con, code)
        if product is None:
            show_status(self.status, f"[{code}] não encontrado.", "error")
            return

        qty = parse_int(self.qty_entry.get(), minimum=1)
        if qty is None:
            show_status(self.status, "Quantidade inválida (número inteiro, 1 ou mais).", "error")
            return

        in_cart = sum(i.quantity for i in self.cart if i.product_id == product.id)
        available = product.quantity - in_cart
        if available <= 0:
            show_status(self.status, f"Estoque esgotado para '{product.name}'.", "error")
            return
        if qty > available:
            show_status(self.status,
                        f"Estoque disponível de '{product.name}': {available}.", "error")
            return

        price, name = product.price_cents, product.name
        if product.unit_price_cents is not None and messagebox.askyesno(
                "Preço avulso",
                f"'{product.name}' tem preço avulso ({fmt_money(product.unit_price_cents)}).\n\n"
                "Vender por unidade?",
                parent=self.winfo_toplevel(),
        ):
            price, name = product.unit_price_cents, f"{product.name} (un.)"

        self._add_item(product, price, name, qty)
        self.qty_entry.delete(0, "end")
        self.qty_entry.insert(0, "1")
        self._refresh()
        show_status(self.status, f"{qty}x {name} adicionado.", "ok")
        self.code_entry.focus_set()

    def _remove_selected(self) -> None:
        iid = self.table.selected_iid()
        if iid is None:
            show_status(self.status, "Selecione um item na tabela para remover.", "info")
            return
        removed = self.cart.pop(int(iid))
        self._refresh()
        show_status(self.status, f"'{removed.name}' removido do carrinho.", "info")
        self.code_entry.focus_set()

    def _cancel_sale(self) -> None:
        if not self.cart:
            return
        if messagebox.askyesno("Cancelar venda", "Descartar todos os itens do carrinho?",
                               parent=self.winfo_toplevel()):
            self.cart.clear()
            self._refresh()
            show_status(self.status, "Venda cancelada.", "info")
        self.code_entry.focus_set()

    # ----- finalização

    def _on_f10(self, _event=None) -> None:
        if self.winfo_ismapped():
            self._finalize()

    def _finalize(self) -> None:
        if not self.cart:
            show_status(self.status, "O carrinho está vazio.", "error")
            return

        total = sum(item.subtotal_cents for item in self.cart)
        dialog = PaymentDialog(self, total)
        dialog.show()
        if dialog.result is None:
            self.code_entry.focus_set()
            return
        method, paid = dialog.result

        root = self.winfo_toplevel()
        try:
            receipt = db.record_sale(self.con, self.cart, method, paid)
        except db.StockError as exc:
            messagebox.showerror(
                "Estoque insuficiente",
                f"Estoque insuficiente para '{exc.product_name}'.\n"
                "Venda cancelada, nada foi alterado.",
                parent=root)
            return
        except (ValueError, sqlite3.Error) as exc:
            messagebox.showerror("Erro ao registrar a venda",
                                 f"{exc}\n\nNada foi alterado.", parent=root)
            return

        self.cart.clear()
        self._refresh()
        message = f"Venda #{receipt.sale_id} concluída: {fmt_money(receipt.total_cents)} ({method})."
        show_status(self.status, message, "ok")
        if receipt.change_cents:
            messagebox.showinfo("Venda concluída",
                                f"Venda #{receipt.sale_id} concluída!\n\n"
                                f"Troco: {fmt_money(receipt.change_cents)}",
                                parent=root)
        self.code_entry.focus_set()
