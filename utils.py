"""Funções utilitárias de formatação e leitura de valores digitados."""
from __future__ import annotations

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal


def fmt_money(cents: int) -> str:
    texto = f"{cents / 100:,.2f}"
    texto = texto.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def parse_money(text: str) -> int | None:
    """Converte '12,50', 'R$ 12,50' ou '1.250,50' em centavos. Devolve None se inválido."""
    limpo = text.strip().replace("R$", "").replace(" ", "")
    if "," in limpo:
        limpo = limpo.replace(".", "").replace(",", ".")
    try:
        value = Decimal(limpo)
    except Exception:
        return None
    if not value.is_finite() or value < 0:
        return None
    return int((value * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def parse_int(text: str, minimum: int | None = None, maximum: int | None = None) -> int | None:
    """Converte para inteiro respeitando os limites. Devolve None se inválido."""
    try:
        value = int(text.strip())
    except ValueError:
        return None
    if minimum is not None and value < minimum:
        return None
    if maximum is not None and value > maximum:
        return None
    return value


def parse_date(text: str) -> str | None:
    """Aceita AAAA-MM-DD ou DD/MM/AAAA (vazio = hoje). Devolve ISO ou None se inválida."""
    raw = text.strip()
    if not raw:
        return date.today().isoformat()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def today_br() -> str:
    return date.today().strftime("%d/%m/%Y")


def iso_to_br(iso_day: str) -> str:
    try:
        return datetime.strptime(iso_day, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return iso_day


def fmt_datetime(value: str) -> str:
    """'2026-12-07 03:40:00' -> '07/12/2026 03:40:00'."""
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M:%S")
    except ValueError:
        return value
