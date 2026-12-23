"""Calcul groupé : les filtres sont appliqués UNE seule fois, puis KPI et graphiques lisent
exactement le même sous-ensemble — c'est la garantie de cohérence entre tous les visuels."""
from __future__ import annotations

import pandas as pd

from app.schemas.specs import ChartSpec, FilterSpec, KpiSpec
from app.services.chart_service import compute_chart
from app.services.filter_service import apply_filters
from app.services.formula_service import parse_formula, referenced_columns
from app.services.kpi_service import compute_kpi


def compute_all(df: pd.DataFrame, kpis: list[KpiSpec], charts: list[ChartSpec],
                filters: list[FilterSpec]) -> dict:
    filtered = apply_filters(df, filters)          # FilterError => la requête échoue (filtre invalide)
    return {
        "n_rows_total": int(len(df)),
        "n_rows_filtered": int(len(filtered)),
        "kpis": [compute_kpi(filtered, k).to_dict() for k in kpis],
        "charts": [compute_chart(filtered, c) for c in charts],
    }


def check_config(config: dict, df: pd.DataFrame) -> list[dict]:
    """Détecte les éléments de la configuration qui ne correspondent plus aux colonnes du fichier
    (après une mise à jour des données). Rien n'est supprimé : l'utilisateur décide."""
    cols = set(df.columns)
    issues: list[dict] = []

    def need(visual_id, title, names):
        missing = [n for n in names if n and n not in cols]
        if missing:
            issues.append({"visual_id": visual_id, "title": title, "columns": missing,
                           "message": f"« {title} » utilise des colonnes absentes de cette version : "
                                      + ", ".join(f"« {m} »" for m in missing) + "."})

    for k in config.get("kpis", []):
        names = [k.get("column")]
        if k.get("aggregation") == "formula":
            try:
                names = referenced_columns(parse_formula(k.get("formula") or ""))
                names = [n for n in names if n not in cols and not _fuzzy_in(n, cols)]
            except Exception:
                names = []
        need(k.get("id"), k.get("title", ""), names)
    for c in config.get("charts", []):
        need(c.get("id"), c.get("title", ""), [c.get("x"), c.get("y"), *(c.get("table_columns") or []), c.get("sort_by")])
    for f in config.get("filters", []):
        need(None, f"Filtre sur {f.get('column')}", [f.get("column")])
    return issues


def _fuzzy_in(name: str, cols: set[str]) -> bool:
    from app.utils.parsing import normalize_key
    return normalize_key(name) in {normalize_key(c) for c in cols}
