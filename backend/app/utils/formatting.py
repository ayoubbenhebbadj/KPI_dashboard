"""Formatage français (utilisé pour les exports et messages ; le front applique les mêmes règles)."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

from app.utils.parsing import is_missing


def format_number_fr(value, decimals: int = 2, thousands_sep: str = " ") -> str:
    """1250.5 -> '1 250,50'."""
    if is_missing(value):
        return ""
    # Arrondi « commercial » (0,5 -> vers le haut), comme Excel ; pas l'arrondi bancaire de Python.
    rounded = Decimal(repr(float(value))).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    text = f"{rounded:,.{decimals}f}"
    return text.replace(",", "\x00").replace(".", ",").replace("\x00", thousands_sep)


def format_date_fr(value) -> str:
    """2026-12-20 -> '20/12/2026'."""
    if is_missing(value):
        return ""
    return pd.Timestamp(value).strftime("%d/%m/%Y")
