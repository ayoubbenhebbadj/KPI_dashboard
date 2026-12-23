"""Suggestions automatiques de KPI et de graphiques, fondées UNIQUEMENT sur les types détectés.

Aucune hypothèse métier : une colonne numérique n'est jamais présumée être un « chiffre d'affaires ».
Une heuristique de nom simple (prix, taux, note...) propose une moyenne plutôt qu'une somme ;
l'utilisateur peut tout modifier.
"""
from __future__ import annotations

import re
import unicodedata

import pandas as pd

from app.schemas.specs import ChartSpec, DashboardConfig, KpiSpec, LayoutItem
from app.services.analysis_service import ColumnProfile

_MEAN_HINTS = {"prix", "tarif", "taux", "pourcentage", "pct", "ratio", "note", "age", "score", "marge", "moyenne"}
MAX_DEFAULT_KPIS = 6
MAX_DEFAULT_CHARTS = 6


def _tokens(name: str) -> set[str]:
    d = unicodedata.normalize("NFKD", name)
    plain = "".join(c for c in d if not unicodedata.combining(c)).casefold()
    return set(re.split(r"[^a-z0-9]+", plain))


def _mean_like(name: str) -> bool:
    return bool(_tokens(name) & _MEAN_HINTS)


def _granularity(df: pd.DataFrame, col: str) -> str:
    x = df[col].dropna()
    if x.empty:
        return "mois"
    days = (x.max() - x.min()).days
    return "jour" if days <= 90 else ("mois" if days <= 5 * 365 else "annee")


def suggest(df: pd.DataFrame, profiles: list[ColumnProfile]) -> dict:
    numerics = [p for p in profiles if p.kind == "numeric" and p.n_distinct > 1]
    dates = [p for p in profiles if p.kind == "date" and p.n_distinct > 1]
    categoricals = sorted([p for p in profiles if p.kind == "categorical" and p.n_distinct >= 2],
                          key=lambda p: p.n_distinct)
    texts = [p for p in profiles if p.kind == "text" and 2 <= p.n_distinct <= 5000]
    idents = [p for p in profiles if p.kind == "identifier" and p.n_distinct >= 2]

    def agg_for(p: ColumnProfile) -> str:
        return "mean" if _mean_like(p.name) else "sum"

    def agg_word(a: str) -> str:
        return "Moyenne" if a == "mean" else "Somme"

    # ------------------------------------------------------------------ KPI
    kpis: list[KpiSpec] = [KpiSpec(title="Nombre de lignes", aggregation="count")]
    for p in (idents[:1] + categoricals[:1] + texts[:1])[:2]:
        kpis.append(KpiSpec(title=f"Valeurs distinctes : {p.name}", aggregation="distinct", column=p.name))
    for p in numerics:
        a = agg_for(p)
        kpis.append(KpiSpec(title=f"{agg_word(a)} de {p.name}", aggregation=a, column=p.name))
    for p in numerics[:3]:
        other = "mean" if agg_for(p) == "sum" else "sum"
        kpis.append(KpiSpec(title=f"{agg_word(other)} de {p.name}", aggregation=other, column=p.name))
    for p in [q for q in profiles if q.n_missing > 0 and q.kind != "empty"][:3]:
        kpis.append(KpiSpec(title=f"Valeurs manquantes : {p.name}", aggregation="missing_rate", column=p.name))
    for i, k in enumerate(kpis, 1):
        k.id = f"kpi-{i}"

    # --------------------------------------------------------------- graphiques
    charts: list[ChartSpec] = []

    def add(**kw):
        charts.append(ChartSpec(**kw))

    def measure(i: int):
        """(agg, y) pour le i-ème graphique : numérique en rotation, sinon nombre de lignes."""
        if not numerics:
            return "count", None, "Nombre de lignes"
        p = numerics[i % len(numerics)]
        a = agg_for(p)
        return a, p.name, f"{agg_word(a)} de {p.name}"

    for p in dates[:1]:
        for i in range(min(2, max(1, len(numerics)))):
            a, y, label = measure(i)
            add(type="line", title=f"{label} par période ({p.name})", x=p.name, y=y, aggregation=a,
                granularity=_granularity(df, p.name))
    bar_sources = [(p, None) for p in categoricals[:3]] + [(p, 10) for p in texts[:1]]
    for i, (p, top) in enumerate(bar_sources):
        a, y, label = measure(i)
        title = f"{label} par {p.name}" + (" (10 premiers)" if top else "")
        add(type="bar", title=title, x=p.name, y=y, aggregation=a, top_n=top or (15 if p.n_distinct > 15 else None))
    for p in categoricals:
        if 2 <= p.n_distinct <= 8:
            a, y, label = measure(0)
            if a == "mean":
                a, y, label = "count", None, "Nombre de lignes"
            add(type="donut", title=f"Répartition : {label.lower()} par {p.name}", x=p.name, y=y, aggregation=a)
            break
    for p in numerics[:2]:
        add(type="histogram", title=f"Distribution de {p.name}", x=p.name, bins=20)
    if len(numerics) >= 2:
        add(type="scatter", title=f"{numerics[0].name} et {numerics[1].name}", x=numerics[0].name, y=numerics[1].name)
    add(type="table", title="Données détaillées", limit=100)
    for i, c in enumerate(charts, 1):
        c.id = f"chart-{i}"

    return {
        "kpis": [k.model_dump() for k in kpis],
        "charts": [c.model_dump() for c in charts],
        "default_kpi_ids": [k.id for k in kpis[:MAX_DEFAULT_KPIS]],
        "default_chart_ids": [c.id for c in _pick_default_charts(charts)],
    }


def _pick_default_charts(charts: list[ChartSpec]) -> list[ChartSpec]:
    """Un mélange varié : on garde l'ordre, au plus 2 graphiques du même type, le tableau toujours."""
    picked, per_type = [], {}
    for c in charts:
        if c.type == "table":
            continue
        if per_type.get(c.type, 0) < 2 and len(picked) < MAX_DEFAULT_CHARTS - 1:
            picked.append(c)
            per_type[c.type] = per_type.get(c.type, 0) + 1
    table = [c for c in charts if c.type == "table"]
    return picked + table[:1]


def default_config(df: pd.DataFrame, profiles: list[ColumnProfile]) -> dict:
    s = suggest(df, profiles)
    kpi_ids, chart_ids = set(s["default_kpi_ids"]), set(s["default_chart_ids"])
    kpis = [k for k in s["kpis"] if k["id"] in kpi_ids]
    charts = [c for c in s["charts"] if c["id"] in chart_ids]

    layout, x, y = [], 0, 0
    for k in kpis:                                   # cartes KPI : 4 par ligne
        layout.append(LayoutItem(id=k["id"], x=x, y=y, w=3, h=2))
        x += 3
        if x >= 12:
            x, y = 0, y + 2
    if x:
        y += 2
    x = 0
    for c in charts:                                 # graphiques : 2 par ligne, tableau pleine largeur
        w = 12 if c["type"] == "table" else 6
        if x + w > 12:
            x, y = 0, y + 5
        layout.append(LayoutItem(id=c["id"], x=x, y=y, w=w, h=5 if w == 6 else 7))
        x += w
        if x >= 12:
            x, y = 0, y + (5 if w == 6 else 7)
    cfg = DashboardConfig(kpis=kpis, charts=charts, layout=layout)
    return cfg.model_dump(mode="json")
