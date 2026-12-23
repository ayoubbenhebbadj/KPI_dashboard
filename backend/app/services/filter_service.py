"""Filtres interactifs. UNE seule fonction (`apply_filters`) sert à tous les visuels :
c'est ce qui garantit que KPI et graphiques restent cohérents entre eux.
"""
from __future__ import annotations

import pandas as pd
from pandas.api.types import is_bool_dtype, is_datetime64_any_dtype, is_numeric_dtype

from app.core.config import LOW_CARDINALITY_MAX
from app.core.errors import FilterError
from app.schemas.specs import FilterSpec
from app.utils.parsing import normalize_key, parse_date, parse_number


def column_kind(series: pd.Series) -> str:
    """'numeric' | 'date' | 'text' d'après le type pandas (le typage est fait à l'import)."""
    if is_datetime64_any_dtype(series):
        return "date"
    if is_numeric_dtype(series) and not is_bool_dtype(series):
        return "numeric"
    return "text"


def _get_column(df: pd.DataFrame, name: str) -> pd.Series:
    if name not in df.columns:
        raise FilterError(f"Colonne introuvable pour le filtre : « {name} ».")
    return df[name]


def build_mask(df: pd.DataFrame, f: FilterSpec) -> pd.Series | None:
    """Masque booléen du filtre, ou None si le filtre est inactif."""
    col = _get_column(df, f.column)
    kind = column_kind(col)

    if f.kind == "values":
        if not f.values:
            return None
        try:
            if kind == "numeric":
                mask = col.isin([parse_number(v) for v in f.values])
            elif kind == "date":
                mask = col.dt.normalize().isin([parse_date(v).normalize() for v in f.values])
            else:
                mask = col.isin({str(v) for v in f.values})
        except ValueError as exc:
            raise FilterError(f"Valeur de filtre invalide pour la colonne « {f.column} ».") from exc

    elif f.kind == "range":
        if kind != "numeric":
            raise FilterError(f"Le filtre par plage numérique ne s'applique pas à la colonne « {f.column} ».")
        if f.min is None and f.max is None:
            return None
        mask = pd.Series(True, index=df.index)
        if f.min is not None:
            mask &= col >= f.min
        if f.max is not None:
            mask &= col <= f.max

    elif f.kind == "date_range":
        if kind != "date":
            raise FilterError(f"Le filtre par dates ne s'applique pas à la colonne « {f.column} ».")
        if f.start is None and f.end is None:
            return None
        mask = pd.Series(True, index=df.index)
        if f.start is not None:
            mask &= col >= pd.Timestamp(f.start)
        if f.end is not None:                      # fin incluse : toute la journée
            mask &= col < pd.Timestamp(f.end) + pd.Timedelta(days=1)

    else:  # text
        if kind != "text":
            raise FilterError(f"La recherche texte ne s'applique pas à la colonne « {f.column} ».")
        query = normalize_key(f.text or "")
        if not query:
            return None
        keys = col.map(lambda v: "" if pd.isna(v) else normalize_key(v))
        mask = keys.str.contains(query, regex=False)

    if f.include_missing:
        mask = mask | col.isna()
    return mask.fillna(False)


def apply_filters(df: pd.DataFrame, filters: list[FilterSpec] | None) -> pd.DataFrame:
    """Applique tous les filtres actifs (ET logique). Ne modifie jamais `df`."""
    if not filters:
        return df
    combined = pd.Series(True, index=df.index)
    for f in filters:
        mask = build_mask(df, f)
        if mask is not None:
            combined &= mask
    return df[combined]


def column_domain(df: pd.DataFrame, column: str, search: str | None = None, limit: int = 200) -> dict:
    """Valeurs proposables pour construire un filtre (calculées sur les données non filtrées)."""
    col = _get_column(df, column)
    kind = column_kind(col)
    out: dict = {"column": column, "kind": kind, "n_missing": int(col.isna().sum())}

    if kind == "date":
        x = col.dropna()
        out.update(min=x.min().strftime("%Y-%m-%d") if len(x) else None,
                   max=x.max().strftime("%Y-%m-%d") if len(x) else None)
        return out

    counts = col.value_counts(dropna=True)
    out["n_distinct"] = int(len(counts))
    if kind == "numeric":
        x = col.dropna()
        out.update(min=float(x.min()) if len(x) else None, max=float(x.max()) if len(x) else None)
        if len(counts) > LOW_CARDINALITY_MAX:
            return out

    items = [(v, int(c)) for v, c in counts.items()]
    if search:
        q = normalize_key(search)
        items = [(v, c) for v, c in items if q in normalize_key(v)]
    items.sort(key=lambda t: (-t[1], str(t[0])))
    out["truncated"] = len(items) > limit
    out["values"] = [{"value": v if kind == "text" else float(v), "count": c} for v, c in items[:limit]]
    return out
