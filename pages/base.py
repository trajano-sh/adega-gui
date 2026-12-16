"""Classe base das telas: título, área de conteúdo e gancho on_show."""
from __future__ import annotations

import sqlite3

import customtkinter as ctk


class BasePage(ctk.CTkFrame):
    title = ""

    def __init__(self, master, con: sqlite3.Connection):
        super().__init__(master, fg_color="transparent")
        self.con = con
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            self, text=self.title, font=ctk.CTkFont(size=26, weight="bold")
        ).grid(row=0, column=0, sticky="w", padx=24, pady=(20, 10))

        # As telas montam seus widgets dentro de self.body
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 20))

    def on_show(self) -> None:
        """Chamado toda vez que a tela é exibida (atualize os dados aqui)."""
