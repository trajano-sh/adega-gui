"""Ponto de entrada da Adega: janela principal com menu lateral.

Execute com:  python app.py
"""
from __future__ import annotations

import sqlite3
from tkinter import messagebox

import customtkinter as ctk

import db
from pages.checkout import CheckoutPage
from pages.consulta import ConsultaPage
from pages.estoque import EstoquePage
from pages.historico import HistoricoPage
from pages.produtos import ProdutosPage
from pages.relatorios import RelatoriosPage

NAV = [
    ("Checkout", CheckoutPage),
    ("Produtos", ProdutosPage),
    ("Consulta (bipador)", ConsultaPage),
    ("Estoque baixo", EstoquePage),
    ("Relatório de vendas", RelatoriosPage),
    ("Histórico de vendas", HistoricoPage),
]
ACTIVE_COLOR = ("#3b8ed0", "#1f6aa5")


class App(ctk.CTk):
    def __init__(self, con: sqlite3.Connection):
        super().__init__()
        self.title("Adega - Sistema de vendas")
        self.geometry("1280x760")
        self.minsize(1100, 640)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        sidebar = ctk.CTkFrame(self, width=230, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)
        ctk.CTkLabel(sidebar, text="ADEGA", font=ctk.CTkFont(size=24, weight="bold")).pack(
            pady=(26, 22))

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.grid(row=0, column=1, sticky="nsew")
        content.grid_rowconfigure(0, weight=1)
        content.grid_columnconfigure(0, weight=1)

        self.pages: dict[str, ctk.CTkFrame] = {}
        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        for label, page_class in NAV:
            page = page_class(content, con)
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[label] = page

            button = ctk.CTkButton(
                sidebar, text=label, anchor="w", height=42, fg_color="transparent",
                text_color=("gray10", "gray90"), hover_color=("gray70", "gray30"),
                command=lambda name=label: self.show_page(name),
            )
            button.pack(fill="x", padx=12, pady=3)
            self.nav_buttons[label] = button

        ctk.CTkButton(sidebar, text="Sair", height=38, fg_color="#8b2e2e",
                      hover_color="#6e2424", command=self.destroy).pack(
            side="bottom", fill="x", padx=12, pady=16)

        self.show_page("Checkout")

    def show_page(self, name: str) -> None:
        page = self.pages[name]
        page.tkraise()
        page.on_show()
        for label, button in self.nav_buttons.items():
            button.configure(fg_color=ACTIVE_COLOR if label == name else "transparent")


def main() -> None:
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")

    try:
        con, backup_path = db.connect()
    except sqlite3.Error as exc:
        root = ctk.CTk()
        root.withdraw()
        messagebox.showerror(
            "Erro no banco de dados",
            f"Não foi possível abrir o banco:\n{db.DB_PATH}\n\n{exc}",
        )
        root.destroy()
        return

    try:
        app = App(con)
        if backup_path:
            app.after(400, lambda: messagebox.showinfo(
                "Banco atualizado",
                f"Banco antigo detectado e migrado.\nBackup salvo em:\n{backup_path}",
                parent=app))
        app.mainloop()
    finally:
        con.close()


if __name__ == "__main__":
    main()
