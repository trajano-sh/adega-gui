"""Janelas modais: quantidade, pagamento e cadastro/edição de produto."""
from __future__ import annotations

import tkinter as tk
from typing import Callable

import customtkinter as ctk

import db
from pages.widgets import STATUS_COLORS, show_status
from utils import fmt_money, parse_int, parse_money


class ModalDialog(ctk.CTkToplevel):
    """Janela modal centralizada sobre a janela principal. Use .show() para esperar o fechamento."""

    def __init__(self, parent, title: str, width: int, height: int):
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        root = parent.winfo_toplevel()
        self.transient(root)
        x = root.winfo_rootx() + max((root.winfo_width() - width) // 2, 40)
        y = root.winfo_rooty() + max((root.winfo_height() - height) // 2, 40)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.bind("<Escape>", lambda _e: self.destroy())
        # O CTkToplevel precisa aparecer na tela antes de capturar o foco
        self.after(150, self._take_focus)

    def _take_focus(self) -> None:
        try:
            self.grab_set()
            self.focus_force()
        except tk.TclError:
            pass  # fechada antes de aparecer

    def focus_later(self, widget) -> None:
        def focus() -> None:
            try:
                widget.focus_set()
            except tk.TclError:
                pass

        self.after(250, focus)

    def show(self) -> None:
        self.wait_window(self)


# --------------------------------------------------------------------------- quantidade

class QuantityDialog(ModalDialog):
    def __init__(self, parent, title: str, prompt: str, minimum: int = 1,
                 maximum: int | None = None):
        super().__init__(parent, title, 420, 230)
        self.result: int | None = None
        self.minimum = minimum
        self.maximum = maximum
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self, text=prompt, wraplength=370, justify="left", anchor="w").grid(
            row=0, column=0, sticky="w", padx=24, pady=(24, 8)
        )
        self.entry = ctk.CTkEntry(self, height=38)
        self.entry.grid(row=1, column=0, sticky="ew", padx=24)
        self.entry.bind("<Return>", self._confirm)
        self.error = ctk.CTkLabel(self, text="", anchor="w")
        self.error.grid(row=2, column=0, sticky="w", padx=24, pady=(6, 0))

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.grid(row=3, column=0, sticky="e", padx=24, pady=16)
        ctk.CTkButton(buttons, text="Cancelar", width=100, fg_color="gray30",
                      hover_color="gray25", command=self.destroy).pack(side="left", padx=(0, 8))
        ctk.CTkButton(buttons, text="OK", width=100, command=self._confirm).pack(side="left")
        self.focus_later(self.entry)

    def _confirm(self, _event=None) -> None:
        value = parse_int(self.entry.get(), self.minimum, self.maximum)
        if value is None:
            if self.maximum is not None:
                limit = f"entre {self.minimum} e {self.maximum}"
            else:
                limit = f"(mínimo {self.minimum})"
            show_status(self.error, f"Digite um número inteiro {limit}.", "error")
            return
        self.result = value
        self.destroy()


def ask_quantity(parent, title: str, prompt: str, minimum: int = 1,
                 maximum: int | None = None) -> int | None:
    dialog = QuantityDialog(parent, title, prompt, minimum, maximum)
    dialog.show()
    return dialog.result


# --------------------------------------------------------------------------- pagamento

class PaymentDialog(ModalDialog):
    """Escolha da forma de pagamento. result = (forma, valor pago em centavos) ou None."""

    def __init__(self, parent, total_cents: int):
        super().__init__(parent, "Pagamento", 560, 400)
        self.total = total_cents
        self.method = db.PAYMENT_METHODS[0]
        self.result: tuple[str, int] | None = None
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self, text="Total a pagar", text_color=STATUS_COLORS["info"]).grid(
            row=0, column=0, pady=(24, 0)
        )
        ctk.CTkLabel(
            self,
            text=fmt_money(total_cents),
            font=ctk.CTkFont(size=38, weight="bold"),
            text_color=STATUS_COLORS["ok"],
        ).grid(row=1, column=0)

        self.methods = ctk.CTkSegmentedButton(
            self, values=list(db.PAYMENT_METHODS), command=self._on_method
        )
        self.methods.set(self.method)
        self.methods.grid(row=2, column=0, sticky="ew", padx=24, pady=(18, 10))

        self.cash_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.cash_frame.grid(row=3, column=0, sticky="ew", padx=24)
        self.cash_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self.cash_frame, text="Valor recebido", anchor="w").grid(
            row=0, column=0, sticky="w"
        )
        self.received = ctk.CTkEntry(self.cash_frame, height=38, placeholder_text="Ex.: 50,00")
        self.received.grid(row=1, column=0, sticky="ew")
        self.received.bind("<KeyRelease>", self._update_change)
        self.change_label = ctk.CTkLabel(
            self.cash_frame, text="", font=ctk.CTkFont(size=18, weight="bold"), anchor="w"
        )
        self.change_label.grid(row=2, column=0, sticky="w", pady=(8, 0))

        self.error = ctk.CTkLabel(self, text="", anchor="w")
        self.error.grid(row=4, column=0, sticky="w", padx=24, pady=(6, 0))

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.grid(row=5, column=0, sticky="e", padx=24, pady=16)
        ctk.CTkButton(buttons, text="Cancelar", width=110, fg_color="gray30",
                      hover_color="gray25", command=self.destroy).pack(side="left", padx=(0, 8))
        ctk.CTkButton(buttons, text="Confirmar pagamento", width=190, fg_color="#2e8b57",
                      hover_color="#25704a", command=self._confirm).pack(side="left")

        self.bind("<Return>", self._confirm)
        self.focus_later(self.received)

    @property
    def _is_cash(self) -> bool:
        return self.method == db.CASH

    def _on_method(self, value: str) -> None:
        self.method = value
        show_status(self.error, "", "info")
        if self._is_cash:
            self.cash_frame.grid()
            self.focus_later(self.received)
        else:
            self.cash_frame.grid_remove()

    def _update_change(self, _event=None) -> None:
        text = self.received.get().strip()
        if not text:
            show_status(self.change_label, "", "info")
            return
        paid = parse_money(text)
        if paid is None:
            show_status(self.change_label, "Valor inválido.", "error")
        elif paid >= self.total:
            show_status(self.change_label, f"Troco: {fmt_money(paid - self.total)}", "ok")
        else:
            show_status(self.change_label, f"Faltam {fmt_money(self.total - paid)}", "error")

    def _confirm(self, _event=None) -> None:
        if not self._is_cash:
            self.result = (self.method, self.total)
            self.destroy()
            return
        paid = parse_money(self.received.get())
        if paid is None:
            show_status(self.error, "Informe o valor recebido. Exemplo: 50,00", "error")
            return
        if paid < self.total:
            show_status(self.error, f"Valor insuficiente. Faltam {fmt_money(self.total - paid)}.",
                        "error")
            return
        self.result = (self.method, paid)
        self.destroy()


# --------------------------------------------------------------------------- produto

class ProductDialog(ModalDialog):
    """Cadastro (product=None) ou edição de produto.

    on_save(dados) devolve None quando salvou ou um texto de erro para mostrar na janela.
    As chaves de 'dados': code, name, price_cents, unit_price_cents, quantity, min_stock.
    """

    def __init__(self, parent, on_save: Callable[[dict], str | None],
                 product: db.Product | None = None):
        editing = product is not None
        super().__init__(parent, "Editar produto" if editing else "Novo produto", 460,
                         560 if editing else 660)
        self.editing = editing
        self.product = product
        self._on_save = on_save
        self.grid_columnconfigure(0, weight=1)

        form = ctk.CTkFrame(self, fg_color="transparent")
        form.grid(row=0, column=0, sticky="ew", padx=24, pady=(8, 0))
        form.grid_columnconfigure(0, weight=1)
        self.form = form
        self._row = 0

        self.code_entry = self._field("Código de barras", "Bipe ou digite o código")
        self.name_entry = self._field("Nome")
        self.price_entry = self._field("Preço (R$)", "Ex.: 12,50")

        self.unit_var = ctk.BooleanVar(value=False)
        self.unit_check = ctk.CTkCheckBox(
            form, text="Também é vendido por unidade avulsa", variable=self.unit_var,
            command=self._toggle_unit,
        )
        self.unit_check.grid(row=self._next_row(), column=0, sticky="w", pady=(14, 0))
        self.unit_entry = self._field("Preço da unidade avulsa (R$)", "Ex.: 3,50")

        self.quantity_entry = None
        if not editing:
            self.quantity_entry = self._field("Quantidade em estoque", "0")
        self.min_entry = self._field("Estoque mínimo para alerta")

        self.keep_open = ctk.BooleanVar(value=False)
        if not editing:
            ctk.CTkCheckBox(form, text="Cadastrar outro produto após salvar",
                            variable=self.keep_open).grid(
                row=self._next_row(), column=0, sticky="w", pady=(14, 0))

        self.message = ctk.CTkLabel(self, text="", anchor="w", wraplength=400, justify="left")
        self.message.grid(row=1, column=0, sticky="w", padx=24, pady=(8, 0))

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.grid(row=2, column=0, sticky="e", padx=24, pady=14)
        ctk.CTkButton(buttons, text="Cancelar", width=100, fg_color="gray30",
                      hover_color="gray25", command=self.destroy).pack(side="left", padx=(0, 8))
        ctk.CTkButton(buttons, text="Salvar", width=120, command=self._confirm).pack(side="left")

        # O leitor de código de barras termina com Enter: avança de campo em vez de salvar
        self.code_entry.bind("<Return>", self._code_enter)
        self.bind("<Return>", self._confirm)

        self._fill(product)
        self.focus_later(self.name_entry if editing else self.code_entry)

    # ----- montagem

    def _next_row(self) -> int:
        row = self._row
        self._row += 1
        return row

    def _field(self, label: str, placeholder: str = "") -> ctk.CTkEntry:
        ctk.CTkLabel(self.form, text=label, anchor="w").grid(
            row=self._next_row(), column=0, sticky="w", pady=(10, 0))
        entry = ctk.CTkEntry(self.form, height=34, placeholder_text=placeholder)
        entry.grid(row=self._next_row(), column=0, sticky="ew")
        return entry

    def _fill(self, product: db.Product | None) -> None:
        self.min_entry.insert(0, str(db.DEFAULT_MIN_STOCK))
        self.unit_entry.configure(state="disabled")
        if product is None:
            return
        self.code_entry.insert(0, product.code)
        self.code_entry.configure(state="disabled")  # o código não muda na edição
        self.name_entry.insert(0, product.name)
        self.price_entry.insert(0, f"{product.price_cents / 100:.2f}".replace(".", ","))
        self.min_entry.delete(0, "end")
        self.min_entry.insert(0, str(product.min_stock))
        if product.unit_price_cents is not None:
            self.unit_var.set(True)
            self._toggle_unit()
            self.unit_entry.insert(0, f"{product.unit_price_cents / 100:.2f}".replace(".", ","))

    def _toggle_unit(self) -> None:
        if self.unit_var.get():
            self.unit_entry.configure(state="normal")
            self.unit_entry.focus_set()
        else:
            self.unit_entry.configure(state="normal")
            self.unit_entry.delete(0, "end")
            self.unit_entry.configure(state="disabled")

    def _code_enter(self, _event=None) -> str:
        self.name_entry.focus_set()
        return "break"  # impede o Enter de disparar o "Salvar"

    # ----- validação e salvamento

    def _error(self, text: str, widget=None) -> None:
        show_status(self.message, text, "error")
        if widget is not None:
            widget.focus_set()

    def _collect(self) -> dict | None:
        code = self.product.code if self.editing else self.code_entry.get().strip()
        if not code:
            self._error("Informe o código de barras.", self.code_entry)
            return None
        name = self.name_entry.get().strip()
        if not name:
            self._error("Informe o nome do produto.", self.name_entry)
            return None
        price = parse_money(self.price_entry.get())
        if price is None:
            self._error("Preço inválido. Exemplo: 12,50", self.price_entry)
            return None

        unit_price = None
        if self.unit_var.get():
            unit_price = parse_money(self.unit_entry.get())
            if unit_price is None:
                self._error("Preço avulso inválido. Exemplo: 3,50", self.unit_entry)
                return None

        if self.editing:
            quantity = self.product.quantity
        else:
            quantity = parse_int(self.quantity_entry.get(), minimum=0)
            if quantity is None:
                self._error("Quantidade inválida (número inteiro, 0 ou mais).",
                            self.quantity_entry)
                return None

        raw_min = self.min_entry.get().strip()
        min_stock = db.DEFAULT_MIN_STOCK if not raw_min else parse_int(raw_min, minimum=0)
        if min_stock is None:
            self._error("Estoque mínimo inválido (número inteiro, 0 ou mais).", self.min_entry)
            return None

        return {
            "code": code,
            "name": name,
            "price_cents": price,
            "unit_price_cents": unit_price,
            "quantity": quantity,
            "min_stock": min_stock,
        }

    def _confirm(self, _event=None) -> None:
        data = self._collect()
        if data is None:
            return
        error = self._on_save(data)
        if error:
            self._error(error)
            return
        if self.editing or not self.keep_open.get():
            self.destroy()
            return
        self._reset_for_next(data["name"])

    def _reset_for_next(self, saved_name: str) -> None:
        for entry in (self.code_entry, self.name_entry, self.price_entry, self.quantity_entry):
            entry.delete(0, "end")
        self.unit_var.set(False)
        self._toggle_unit()
        self.min_entry.delete(0, "end")
        self.min_entry.insert(0, str(db.DEFAULT_MIN_STOCK))
        show_status(self.message, f"'{saved_name}' salvo. Cadastre o próximo.", "ok")
        self.code_entry.focus_set()
