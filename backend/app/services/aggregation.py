"""Règles d'agrégation — LA définition unique de chaque calcul.

Conventions (identiques pour les KPI, les graphiques et les formules) :
- Les valeurs manquantes sont ignorées par somme, moyenne, médiane, min, max.
- Somme d'un ensemble vide = 0 ; moyenne/médiane/min/max d'un ensemble vide = None (« — »).
- « distinct » ignore les valeurs manquantes.
- Les colonnes texte (dont les identifiants) ne peuvent pas être additionnées ni moyennées.
"""
from __future__ import annotations

import pandas as pd

from app.core.errors import KpiError
from app.services.filter_service import column_kind

NUMERIC_ONLY = {"sum", "mean", "median"}
DATE_OR_NUMERIC = {"min", "max"}
ANY_COLUMN = {"count_values", "distinct", "missing", "missing_rate"}


def allowed_aggregations(kind: str) -> list[str]:
    """Agrégations mathématiquement valides pour un type de colonne ('numeric'|'date'|'text')."""
    allowed = ["count"] + sorted(ANY_COLUMN)
    if kind in ("numeric", "date"):
        allowed += sorted(DATE_OR_NUMERIC)
    if kind == "numeric":
        allowed += sorted(NUMERIC_ONLY)
    return allowed


def check_aggregation(series: pd.Series | None, column: str | None, agg: str) -> None:
    if agg == "count":
        return
    if series is None:
        raise KpiError(f"Colonne introuvable : « {column} ».")
    kind = column_kind(series)
    if agg not in allowed_aggregations(kind):
        raise KpiError(
            f"Cette agrégation n'est pas applicable à la colonne « {column} » "
            f"(type : {'texte' if kind == 'text' else kind})."
        )


def aggregate_series(s: pd.Series, agg: str):
    """Agrège une série. Retourne int/float/Timestamp ou None (valeur indéfinie)."""
    n = len(s)
    present = int(s.notna().sum())
    if agg == "count":
        return n
    if agg == "count_values":
        return present
    if agg == "missing":
        return n - present
    if agg == "missing_rate":
        return None if n == 0 else 100.0 * (n - present) / n
    if agg == "distinct":
        return int(s.nunique(dropna=True))
    if agg == "sum":
        return float(s.sum(min_count=0))
    if present == 0:
        return None
    if agg == "mean":
        return float(s.mean())
    if agg == "median":
        return float(s.median())
    if agg == "min":
        v = s.min()
        return v if column_kind(s) == "date" else float(v)
    if agg == "max":
        v = s.max()
        return v if column_kind(s) == "date" else float(v)
    raise KpiError(f"Agrégation inconnue : « {agg} ».")
