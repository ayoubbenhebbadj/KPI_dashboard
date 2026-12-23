"""Données des graphiques. Les agrégats passent par `group_aggregate` (mêmes règles que les KPI)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.core.errors import ChartError, UserFacingError
from app.schemas.specs import AGGREGATION_LABELS_FR, ChartSpec
from app.services.analysis_service import json_safe
from app.services.filter_service import column_kind
from app.services.kpi_service import group_aggregate

ADDITIVE = {"sum", "count", "count_values", "missing"}      # parties d'un tout (secteurs)
MAX_SCATTER_POINTS = 2000


def _need_column(df: pd.DataFrame, name: str | None, what: str) -> pd.Series:
    if not name or name not in df.columns:
        raise ChartError(f"Colonne introuvable pour {what} : « {name} ».")
    return df[name]


def _numeric(df: pd.DataFrame, name: str | None, what: str) -> pd.Series:
    s = _need_column(df, name, what)
    if column_kind(s) != "numeric":
        raise ChartError(f"La colonne « {name} » n'est pas numérique ({what}).")
    return s


def _grouped(df: pd.DataFrame, spec: ChartSpec) -> dict:
    x = _need_column(df, spec.x, "l'axe X")
    if spec.aggregation != "count":
        _need_column(df, spec.y, "l'axe Y")
    is_pie = spec.type in ("pie", "donut")
    if is_pie and spec.aggregation not in ADDITIVE:
        raise ChartError("Un graphique en secteurs ne convient qu'aux totaux (somme, nombre de lignes, "
                         "nombre de valeurs renseignées ou manquantes), pas à une moyenne, un minimum ou un maximum.")
    ordered = spec.type in ("line", "area")
    sort = "label" if ordered and column_kind(x) != "date" else spec.sort
    res = group_aggregate(df, spec.x, spec.aggregation, spec.y, spec.granularity, sort, spec.top_n)

    groups = res["groups"]
    if is_pie:
        if any((g["value"] or 0) < 0 for g in groups) or (res["total"] or 0) < 0:
            raise ChartError("Un graphique en secteurs ne peut pas représenter des valeurs négatives. "
                             "Choisissez un histogramme ou un graphique en barres.")
        if res["truncated"]:      # somme additive : le reste est calculé exactement
            shown = sum(g["value"] or 0 for g in groups)
            groups.append({"key": "__autres__", "label": "Autres", "n_rows": None,
                           "value": (res["total"] or 0) - shown})
    return {"x": spec.x, "y": spec.y, "aggregation": spec.aggregation,
            "aggregation_label": AGGREGATION_LABELS_FR[spec.aggregation],
            "groups": groups, "n_groups_total": res["n_groups_total"],
            "truncated": res["truncated"], "total": res["total"]}


def _histogram(df: pd.DataFrame, spec: ChartSpec) -> dict:
    s = _numeric(df, spec.x, "l'histogramme")
    values = s.dropna().to_numpy(dtype=float)
    out = {"x": spec.x, "n_values": int(len(values)), "n_missing": int(s.isna().sum()), "bins": []}
    if len(values) == 0:
        return out
    if values.min() == values.max():
        out["bins"] = [{"start": float(values[0]), "end": float(values[0]), "count": int(len(values))}]
        return out
    counts, edges = np.histogram(values, bins=spec.bins)
    out["bins"] = [{"start": float(edges[i]), "end": float(edges[i + 1]), "count": int(counts[i])}
                   for i in range(len(counts))]
    assert sum(b["count"] for b in out["bins"]) == len(values)
    return out


def _scatter(df: pd.DataFrame, spec: ChartSpec) -> dict:
    _numeric(df, spec.x, "l'axe X")
    _numeric(df, spec.y, "l'axe Y")
    pairs = df[[spec.x, spec.y]].dropna()
    n_total = len(pairs)
    sampled = n_total > MAX_SCATTER_POINTS
    if sampled:                                   # échantillon déterministe, signalé à l'utilisateur
        pairs = pairs.sample(n=MAX_SCATTER_POINTS, random_state=0).sort_index()
    return {"x": spec.x, "y": spec.y, "points": pairs.to_numpy(dtype=float).tolist(),
            "n_points_total": int(n_total), "sampled": sampled}


def _table(df: pd.DataFrame, spec: ChartSpec) -> dict:
    cols = spec.table_columns or list(df.columns)
    for c in cols:
        _need_column(df, c, "le tableau")
    view = df[cols]
    if spec.sort_by:
        _need_column(df, spec.sort_by, "le tri")
        view = df.sort_values(spec.sort_by, ascending=not spec.descending, na_position="last",
                              kind="stable")[cols]
    page = view.iloc[spec.offset: spec.offset + spec.limit]
    rows = [{k: json_safe(v) for k, v in r.items()} for r in page.to_dict("records")]
    return {"columns": cols, "rows": rows, "total_rows": int(len(view)),
            "offset": spec.offset, "limit": spec.limit}


def compute_chart(df: pd.DataFrame, spec: ChartSpec) -> dict:
    """`df` est déjà filtré. Une erreur est renvoyée dans le champ `error` du graphique."""
    base = {"id": spec.id, "type": spec.type, "title": spec.title, "n_rows": int(len(df))}
    try:
        if spec.type == "histogram":
            data = _histogram(df, spec)
        elif spec.type == "scatter":
            data = _scatter(df, spec)
        elif spec.type == "table":
            data = _table(df, spec)
        else:
            data = _grouped(df, spec)
        return {**base, **data, "error": None}
    except UserFacingError as exc:
        return {**base, "error": str(exc)}
