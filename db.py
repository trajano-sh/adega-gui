"""Camada de dados e regras de negócio da adega.

Nada aqui usa input()/print(): quem chama (a interface) recebe objetos ou exceções.
"""
from __future__ import annotations

import os
import sqlite3
import sys
from contextlib import closing
from dataclasses import dataclass

DB_ENV_VAR = "ADEGA_DB"
SCHEMA_VERSION = 2
DEFAULT_MIN_STOCK = 5

# Os textos ficam iguais aos do sistema original para não separar o histórico já gravado.
PAYMENT_METHODS = ("Dinheiro", "Pix", "Cartao de debito", "Cartao de credito")
CASH = "Dinheiro"

PRODUCT_COLUMNS = "id, code, name, price_cents, unit_price_cents, quantity, min_stock"


def app_base_dir() -> str:
    """Pasta do .exe (quando empacotado) ou do projeto."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def resolver_caminho_db() -> str:
    """Usa a variável ADEGA_DB, se existir; senão <pasta do app>/data/adega.db."""
    env_db = os.environ.get(DB_ENV_VAR)
    if env_db:
        path = os.path.abspath(env_db)
    else:
        path = os.path.join(app_base_dir(), "data", "adega.db")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


DB_PATH = resolver_caminho_db()


# --------------------------------------------------------------------------- modelos

@dataclass(frozen=True)
class Product:
    id: int
    code: str
    name: str
    price_cents: int
    unit_price_cents: int | None
    quantity: int
    min_stock: int

    @property
    def is_low(self) -> bool:
        return self.quantity <= self.min_stock

    @property
    def stock_value_cents(self) -> int:
        return self.price_cents * self.quantity


@dataclass
class CartItem:
    product_id: int
    code: str
    name: str
    price_cents: int
    quantity: int

    @property
    def subtotal_cents(self) -> int:
        return self.price_cents * self.quantity


@dataclass(frozen=True)
class SaleReceipt:
    sale_id: int
    total_cents: int
    paid_cents: int
    change_cents: int


# --------------------------------------------------------------------------- erros

class StockError(Exception):
    def __init__(self, product_name: str):
        super().__init__(product_name)
        self.product_name = product_name


class DuplicateCodeError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class ProductNotFoundError(Exception):
    pass


# --------------------------------------------------------------------------- schema

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    code TEXT NOT NULL UNIQUE,
    price_cents INTEGER NOT NULL CHECK(price_cents >= 0),
    unit_price_cents INTEGER CHECK(unit_price_cents IS NULL OR unit_price_cents >= 0),
    quantity INTEGER NOT NULL CHECK(quantity >= 0),
    min_stock INTEGER NOT NULL DEFAULT 5 CHECK(min_stock >= 0)
);

CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    total_cents INTEGER NOT NULL CHECK(total_cents >= 0),
    payment_method TEXT NOT NULL,
    paid_cents INTEGER NOT NULL CHECK(paid_cents >= 0),
    change_cents INTEGER NOT NULL CHECK(change_cents >= 0)
);

CREATE TABLE IF NOT EXISTS sale_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
    product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
    product_code TEXT NOT NULL,
    product_name TEXT NOT NULL,
    unit_price_cents INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    subtotal_cents INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sales_created_at ON sales(created_at);
CREATE INDEX IF NOT EXISTS idx_sale_items_sale_id ON sale_items(sale_id);
"""


def migrate(con: sqlite3.Connection, db_path: str) -> str | None:
    """Cria/atualiza o schema. Devolve o caminho do backup se havia um banco antigo."""
    version = con.execute("PRAGMA user_version").fetchone()[0]
    if version >= SCHEMA_VERSION:
        return None

    columns = [row[1] for row in con.execute("PRAGMA table_info(products)")]
    legacy = "price" in columns

    backup_path = None
    if legacy:
        backup_path = f"{db_path}.bak"
        with closing(sqlite3.connect(backup_path)) as backup:
            con.backup(backup)
        con.execute("ALTER TABLE products RENAME TO products_legacy")

    con.executescript(SCHEMA)

    if legacy:
        con.execute(
            """
            INSERT INTO products (id, name, code, price_cents, unit_price_cents, quantity)
            SELECT id, name, code,
                   MAX(CAST(ROUND(price * 100) AS INTEGER), 0),
                   CASE WHEN price_unit IS NULL THEN NULL
                        ELSE MAX(CAST(ROUND(price_unit * 100) AS INTEGER), 0) END,
                   MAX(quantity, 0)
            FROM products_legacy
            """
        )
        con.execute("DROP TABLE products_legacy")

    con.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    con.commit()
    return backup_path


def connect(db_path: str | None = None) -> tuple[sqlite3.Connection, str | None]:
    """Abre o banco, aplica as migrações e devolve (conexão, caminho do backup ou None)."""
    path = db_path or DB_PATH
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys = ON")
    backup_path = migrate(con, path)
    return con, backup_path


# --------------------------------------------------------------------------- produtos

def get_product_by_id(con: sqlite3.Connection, product_id: int) -> Product | None:
    row = con.execute(
        f"SELECT {PRODUCT_COLUMNS} FROM products WHERE id = ?", (product_id,)
    ).fetchone()
    return Product(*row) if row else None


def get_product_by_code(con: sqlite3.Connection, code: str) -> Product | None:
    row = con.execute(
        f"SELECT {PRODUCT_COLUMNS} FROM products WHERE code = ?", (code,)
    ).fetchone()
    return Product(*row) if row else None


def list_products(con: sqlite3.Connection, term: str = "") -> list[Product]:
    """Lista produtos; com 'term' filtra por nome ou código de barras."""
    term = term.strip()
    if term:
        like = f"%{term}%"
        rows = con.execute(
            f"SELECT {PRODUCT_COLUMNS} FROM products"
            " WHERE name LIKE ? OR code LIKE ? ORDER BY name",
            (like, like),
        ).fetchall()
    else:
        rows = con.execute(f"SELECT {PRODUCT_COLUMNS} FROM products ORDER BY name").fetchall()
    return [Product(*row) for row in rows]


def low_stock_products(con: sqlite3.Connection) -> list[Product]:
    rows = con.execute(
        f"SELECT {PRODUCT_COLUMNS} FROM products WHERE quantity <= min_stock"
        " ORDER BY quantity, name"
    ).fetchall()
    return [Product(*row) for row in rows]


def insert_product(
        con: sqlite3.Connection,
        code: str,
        name: str,
        price_cents: int,
        unit_price_cents: int | None,
        quantity: int,
        min_stock: int,
) -> int:
    if con.execute("SELECT 1 FROM products WHERE code = ?", (code,)).fetchone():
        raise DuplicateCodeError(code)
    try:
        cur = con.execute(
            "INSERT INTO products (code, name, price_cents, unit_price_cents, quantity, min_stock)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (code, name, price_cents, unit_price_cents, quantity, min_stock),
        )
        con.commit()
        return int(cur.lastrowid)
    except sqlite3.IntegrityError as exc:
        con.rollback()
        raise ValueError("Valores inválidos para o produto.") from exc


def update_product(
        con: sqlite3.Connection,
        product_id: int,
        name: str,
        price_cents: int,
        unit_price_cents: int | None,
        min_stock: int,
) -> None:
    try:
        cur = con.execute(
            "UPDATE products SET name = ?, price_cents = ?, unit_price_cents = ?, min_stock = ?"
            " WHERE id = ?",
            (name, price_cents, unit_price_cents, min_stock, product_id),
        )
        if cur.rowcount != 1:
            con.rollback()
            raise ProductNotFoundError(product_id)
        con.commit()
    except sqlite3.IntegrityError as exc:
        con.rollback()
        raise ValueError("Valores inválidos para o produto.") from exc


def delete_product(con: sqlite3.Connection, product_id: int) -> None:
    """Remove o produto; o histórico de vendas é mantido (product_id vira NULL)."""
    cur = con.execute("DELETE FROM products WHERE id = ?", (product_id,))
    if cur.rowcount != 1:
        con.rollback()
        raise ProductNotFoundError(product_id)
    con.commit()


def add_stock(con: sqlite3.Connection, product_id: int, amount: int) -> int:
    """Soma 'amount' ao estoque e devolve a nova quantidade."""
    if amount < 1:
        raise ValueError("A quantidade a adicionar deve ser 1 ou mais.")
    cur = con.execute(
        "UPDATE products SET quantity = quantity + ? WHERE id = ?", (amount, product_id)
    )
    if cur.rowcount != 1:
        con.rollback()
        raise ProductNotFoundError(product_id)
    con.commit()
    return con.execute(
        "SELECT quantity FROM products WHERE id = ?", (product_id,)
    ).fetchone()[0]


# --------------------------------------------------------------------------- vendas

def record_sale(
        con: sqlite3.Connection,
        cart: list[CartItem],
        method: str,
        paid_cents: int,
) -> SaleReceipt:
    """Grava a venda e baixa o estoque numa única transação.

    Levanta StockError (estoque insuficiente), ValueError (dados inválidos) ou
    sqlite3.Error. Em qualquer erro nada é alterado.
    """
    if not cart:
        raise ValueError("O carrinho está vazio.")
    if method not in PAYMENT_METHODS:
        raise ValueError(f"Forma de pagamento inválida: {method}")

    total = sum(item.subtotal_cents for item in cart)
    if method == CASH:
        if paid_cents < total:
            raise ValueError("Valor recebido menor que o total.")
        change = paid_cents - total
    else:
        paid_cents, change = total, 0

    try:
        cur = con.execute(
            "INSERT INTO sales (total_cents, payment_method, paid_cents, change_cents)"
            " VALUES (?, ?, ?, ?)",
            (total, method, paid_cents, change),
        )
        sale_id = int(cur.lastrowid)

        for item in cart:
            updated = con.execute(
                "UPDATE products SET quantity = quantity - ? WHERE id = ? AND quantity >= ?",
                (item.quantity, item.product_id, item.quantity),
            )
            if updated.rowcount != 1:
                raise StockError(item.name)
            con.execute(
                "INSERT INTO sale_items (sale_id, product_id, product_code, product_name,"
                " unit_price_cents, quantity, subtotal_cents) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    sale_id,
                    item.product_id,
                    item.code,
                    item.name,
                    item.price_cents,
                    item.quantity,
                    item.subtotal_cents,
                ),
            )
        con.commit()
    except (StockError, sqlite3.Error):
        con.rollback()
        raise

    return SaleReceipt(sale_id, total, paid_cents, change)


# --------------------------------------------------------------------------- relatórios

def sales_summary(con: sqlite3.Connection, day_iso: str) -> tuple[int, int]:
    """(quantidade de vendas, total em centavos) do dia."""
    count, total = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(total_cents), 0) FROM sales WHERE date(created_at) = ?",
        (day_iso,),
    ).fetchone()
    return count, total


def sales_by_payment(con: sqlite3.Connection, day_iso: str) -> list[tuple[str, int, int]]:
    """[(forma, vendas, total)] do dia, da maior para a menor."""
    return con.execute(
        "SELECT payment_method, COUNT(*), SUM(total_cents) FROM sales"
        " WHERE date(created_at) = ? GROUP BY payment_method ORDER BY SUM(total_cents) DESC",
        (day_iso,),
    ).fetchall()


def top_products(
        con: sqlite3.Connection, day_iso: str, limit: int = 5
) -> list[tuple[str, int, int]]:
    """[(produto, quantidade, total)] dos mais vendidos do dia."""
    return con.execute(
        "SELECT i.product_name, SUM(i.quantity), SUM(i.subtotal_cents)"
        " FROM sale_items i JOIN sales s ON s.id = i.sale_id"
        " WHERE date(s.created_at) = ?"
        " GROUP BY i.product_name ORDER BY SUM(i.quantity) DESC LIMIT ?",
        (day_iso, limit),
    ).fetchall()


def recent_sales(con: sqlite3.Connection, limit: int = 50) -> list[tuple[int, str, int, str]]:
    """[(id, data/hora, total, forma de pagamento)] das vendas mais recentes."""
    return con.execute(
        "SELECT id, created_at, total_cents, payment_method FROM sales ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()


def get_sale(con: sqlite3.Connection, sale_id: int) -> tuple[str, int, str, int, int] | None:
    """(data/hora, total, forma, pago, troco) ou None."""
    return con.execute(
        "SELECT created_at, total_cents, payment_method, paid_cents, change_cents"
        " FROM sales WHERE id = ?",
        (sale_id,),
    ).fetchone()


def sale_items(con: sqlite3.Connection, sale_id: int) -> list[tuple[str, str, int, int, int]]:
    """[(código, produto, preço un., quantidade, subtotal)] da venda."""
    return con.execute(
        "SELECT product_code, product_name, unit_price_cents, quantity, subtotal_cents"
        " FROM sale_items WHERE sale_id = ? ORDER BY id",
        (sale_id,),
    ).fetchall()
