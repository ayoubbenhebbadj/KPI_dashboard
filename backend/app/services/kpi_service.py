"""Calcul des KPI et des agrégations par groupe (données des graphiques).

Tout passe par `aggregate_series` (règles uniques) et par `apply_filters` (filtres uniques).
Le frontend n'effectue AUCUN calcul : il affiche `value` et `display` tels quels.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd

from app.core.errors import KpiError, UserFacingError
from app.schemas.specs import AGGREGATION_LABELS_FR, FilterSpec, KpiFormat, KpiSpec
from app.services.aggregation import aggregate_series, check_aggregation
from app.services.filter_service import apply_filters, column_kind
from app.services.formula_service import evaluate_formula
from app.utils.formatting import format_date_fr, format_number_fr

COUNT_LIKE = {"count", "count_values", "distinct", "missing"}
MISSING_LABEL = "(Non renseigné)"
GRANULARITIES = ("jour", "mois", "trimestre", "annee")


@dataclass
class KpiResult:
    id: str | None
    title: str
    aggregation: str
    column: str | None
    value: float | str | None
    display: str
    n_rows: int                      # lignes après filtres
    n_used: int | None = None        # valeurs réellement utilisées (hors manquantes)
    messages: list[str] = field(default_factory=list)
    error: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


# ------------------------------------------------------------------ formatting

def format_value(value, agg: str, fmt: KpiFormat) -> str:
    if value is None:
        return "—"
    if isinstance(value, pd.Timestamp):
        text = format_date_fr(value)
    else:
        decimals = fmt.decimals
        if decimals is None:
            decimals = 0 if agg in COUNT_LIKE else (1 if agg == "missing_rate" else 2)
        text = format_number_fr(value, decimals)
        if agg == "missing_rate" and not fmt.suffix:
            text += " %"
    return f"{fmt.prefix}{text}{(' ' + fmt.suffix) if fmt.suffix else ''}".strip()


def _json_value(v):
    if v is None:
        return None
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, (np.integer, int)):
        return int(v)
    f = float(v)
    return None if np.isnan(f) else f


# ------------------------------------------------------------------------ KPI

def compute_kpi(df: pd.DataFrame, spec: KpiSpec) -> KpiResult:
    """Calcule un KPI sur `df` (déjà filtré)."""
    n_rows = len(df)
    base = dict(id=spec.id, title=spec.title, aggregation=spec.aggregation,
                column=spec.column, n_rows=n_rows)
    try:
        messages: list[str] = []
        n_used = None
        if spec.aggregation == "formula":
            res = evaluate_formula(spec.formula or "", df)
            value, messages = res.value, res.warnings
        else:
            series = None
            if spec.aggregation != "count":
                if spec.column not in df.columns:
                    raise KpiError(f"Colonne introuvable : « {spec.column} ».")
                series = df[spec.column]
            check_aggregation(series, spec.column, spec.aggregation)
            value = n_rows if spec.aggregation == "count" else aggregate_series(series, spec.aggregation)
            if series is not None:
                n_used = int(series.notna().sum())
        if n_rows == 0:
            messages.append("Aucune ligne ne correspond aux filtres actuels.")
        display = format_value(value, spec.aggregation, spec.format)
        return KpiResult(value=_json_value(value), display=display, n_used=n_used,
                         messages=messages, **base)
    except UserFacingError as exc:
        return KpiResult(value=None, display="—", error=str(exc), **base)


def compute_kpis(df: pd.DataFrame, specs: list[KpiSpec],
                 filters: list[FilterSpec] | None = None) -> list[KpiResult]:
    """Filtre UNE fois, puis calcule chaque KPI ; une erreur n'empêche pas les autres."""
    filtered = apply_filters(df, filters)
    return [compute_kpi(filtered, s) for s in specs]


# --------------------------------------------------------- agrégation par groupe

def _group_keys(col: pd.Series, granularity: str | None) -> tuple[pd.Series, str]:
    """Retourne (clés texte triables, genre de tri : 'date'|'numeric'|'text')."""
    kind = column_kind(col)
    if kind == "date":
        g = granularity or "mois"
        if g not in GRANULARITIES:
            raise KpiError(f"Granularité inconnue : « {g} ».")
        if g == "jour":
            keys = col.dt.strftime("%Y-%m-%d")
        elif g == "mois":
            keys = col.dt.strftime("%Y-%m")
        elif g == "trimestre":
            keys = col.dt.year.astype("Int64").astype(str) + "-T" + col.dt.quarter.astype("Int64").astype(str)
            keys = keys.where(col.notna())
        else:
            keys = col.dt.strftime("%Y")
        return keys, "date"
    if kind == "numeric":
        keys = col.map(lambda v: None if pd.isna(v) else (str(int(v)) if float(v).is_integer() else repr(float(v))))
        return keys, "numeric"
    return col, "text"


def _label(key: str, sort_kind: str, granularity: str | None) -> str:
    if sort_kind != "date":
        return key
    g = granularity or "mois"
    y, _, rest = key.partition("-")
    if g == "jour":
        return pd.Timestamp(key).strftime("%d/%m/%Y")
    if g == "mois":
        return f"{rest}/{y}"
    if g == "trimestre":
        return f"{rest} {y}"
    return key


def group_aggregate(df: pd.DataFrame, group_by: str, agg: str, value_column: str | None = None,
                    granularity: str | None = None, sort: str = "value_desc",
                    top_n: int | None = None) -> dict:
    """Agrège `df` (déjà filtré) par groupe. Les lignes sans valeur de groupe forment un groupe
    « (Non renseigné) » afin que la somme des groupes égale le total."""
    if group_by not in df.columns:
        raise KpiError(f"Colonne introuvable : « {group_by} ».")
    if agg not in AGGREGATION_LABELS_FR or agg == "formula":
        raise KpiError(f"Agrégation inconnue : « {agg} ».")
    series = None
    if agg != "count":
        if not value_column or value_column not in df.columns:
            raise KpiError(f"Colonne de valeurs introuvable : « {value_column} ».")
        series = df[value_column]
    check_aggregation(series, value_column, agg)
    if series is not None and column_kind(series) == "date":
        raise KpiError("Cette agrégation de dates n'est pas disponible pour un graphique.")

    keys, sort_kind = _group_keys(df[group_by], granularity)
    keys = keys.reset_index(drop=True)
    sizes = keys.groupby(keys, dropna=False, sort=False).size()

    if agg == "count":
        values = sizes
    else:
        v = series.reset_index(drop=True)
        grp = v.groupby(keys, dropna=False, sort=False)
        present = grp.count()
        if agg == "count_values":
            values = present
        elif agg == "missing":
            values = sizes - present
        elif agg == "missing_rate":
            values = 100.0 * (sizes - present) / sizes
        elif agg == "distinct":
            values = grp.nunique(dropna=True)
        elif agg == "sum":
            values = grp.sum(min_count=0)
        else:
            values = getattr(grp, agg)()          # mean, median, min, max
    rows = []
    missing_row = None
    for k in sizes.index:
        item = {"key": None if pd.isna(k) else k,
                "value": _json_value(values.loc[k] if not pd.isna(k) else values[values.index.isna()].iloc[0]),
                "n_rows": int(sizes.loc[k] if not pd.isna(k) else sizes[sizes.index.isna()].iloc[0])}
        if item["key"] is None:
            item["label"] = MISSING_LABEL
            missing_row = item
        else:
            item["label"] = _label(item["key"], sort_kind, granularity)
            rows.append(item)

    if sort_kind == "date" or sort == "label":
        if sort_kind == "numeric":
            rows.sort(key=lambda r: float(r["key"]))
        else:
            rows.sort(key=lambda r: str(r["key"]).casefold())
    else:
        desc = sort != "value_asc"
        rows.sort(key=lambda r: (r["value"] is None, -(r["value"] or 0) if desc else (r["value"] or 0)))

    n_groups = len(rows) + (1 if missing_row else 0)
    truncated = top_n is not None and len(rows) > top_n
    if top_n is not None:
        rows = rows[:top_n]
    if missing_row:
        rows.append(missing_row)

    total = n_rows = len(df)
    if agg != "count":
        total = aggregate_series(series, agg)
    return {"groups": rows, "n_groups_total": n_groups, "truncated": truncated,
            "total": _json_value(total), "n_rows": n_rows}
