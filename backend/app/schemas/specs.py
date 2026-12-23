"""Schémas de configuration (filtres, KPI) validés par Pydantic.

Ces objets sont ce que le frontend envoie ; le backend reste l'unique source de calcul.
"""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

AGGREGATIONS = ("sum", "mean", "median", "min", "max", "count", "count_values",
                "distinct", "missing", "missing_rate")

AGGREGATION_LABELS_FR = {
    "sum": "Somme",
    "mean": "Moyenne",
    "median": "Médiane",
    "min": "Minimum",
    "max": "Maximum",
    "count": "Nombre de lignes",
    "count_values": "Nombre de valeurs renseignées",
    "distinct": "Nombre de valeurs distinctes",
    "missing": "Nombre de valeurs manquantes",
    "missing_rate": "Taux de valeurs manquantes",
    "formula": "Formule personnalisée",
}


class FilterSpec(BaseModel):
    """Un filtre. Tous les filtres d'une liste se combinent avec ET.

    - values     : valeurs choisies (liste vide = filtre inactif)
    - range      : bornes numériques min/max incluses (les deux vides = inactif)
    - date_range : début/fin incluses (jour entier) ; les deux vides = inactif
    - text       : recherche « contient », insensible à la casse et aux accents
    Les valeurs manquantes sont EXCLUES sauf si include_missing=True.
    """
    column: str
    kind: Literal["values", "range", "date_range", "text"]
    values: list[str | int | float] = Field(default_factory=list)
    min: float | None = None
    max: float | None = None
    start: date | None = None
    end: date | None = None
    text: str | None = None
    include_missing: bool = False

    @model_validator(mode="after")
    def _bounds_ordered(self):
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError("La valeur minimale dépasse la valeur maximale.")
        if self.start and self.end and self.start > self.end:
            raise ValueError("La date de début est postérieure à la date de fin.")
        return self


class KpiFormat(BaseModel):
    decimals: int | None = Field(default=None, ge=0, le=6)   # None = choix automatique
    prefix: str = ""
    suffix: str = ""


class KpiSpec(BaseModel):
    id: str | None = None
    title: str
    aggregation: str
    column: str | None = None
    formula: str | None = Field(default=None, max_length=500)
    format: KpiFormat = Field(default_factory=KpiFormat)

    @model_validator(mode="after")
    def _consistent(self):
        if self.aggregation == "formula":
            if not self.formula or not self.formula.strip():
                raise ValueError("Une formule est requise pour une formule personnalisée.")
        elif self.aggregation not in AGGREGATIONS:
            raise ValueError(f"Agrégation inconnue : « {self.aggregation} ».")
        elif self.aggregation != "count" and not self.column:
            raise ValueError("Une colonne source est requise pour cette agrégation.")
        return self


CHART_TYPES = ("bar", "line", "area", "pie", "donut", "histogram", "scatter", "table")


class ChartSpec(BaseModel):
    """Définition d'un graphique. Les calculs sont faits par le backend uniquement."""
    id: str | None = None
    type: Literal["bar", "line", "area", "pie", "donut", "histogram", "scatter", "table"]
    title: str
    x: str | None = None                       # axe X / colonne de regroupement / colonne de l'histogramme
    y: str | None = None                       # colonne de valeurs (axe Y)
    aggregation: str = "sum"
    granularity: Literal["jour", "mois", "trimestre", "annee"] | None = None
    sort: Literal["value_desc", "value_asc", "label"] = "value_desc"
    top_n: int | None = Field(default=None, ge=1, le=500)
    bins: int = Field(default=20, ge=2, le=100)
    table_columns: list[str] | None = None
    sort_by: str | None = None
    descending: bool = False
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=100, ge=1, le=500)

    @model_validator(mode="after")
    def _consistent(self):
        t = self.type
        if t != "table" and not self.x:
            raise ValueError("Une colonne pour l'axe X est requise.")
        if t == "scatter" and not self.y:
            raise ValueError("Un nuage de points nécessite deux colonnes (X et Y).")
        if t in ("bar", "line", "area", "pie", "donut"):
            if self.aggregation not in AGGREGATIONS:
                raise ValueError(f"Agrégation inconnue : « {self.aggregation} ».")
            if self.aggregation != "count" and not self.y:
                raise ValueError("Une colonne de valeurs (axe Y) est requise pour cette agrégation.")
        return self


class LayoutItem(BaseModel):
    id: str
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    w: int = Field(ge=1, le=12)
    h: int = Field(ge=1, le=40)


class DashboardConfig(BaseModel):
    schema_version: int = 1
    kpis: list[KpiSpec] = Field(default_factory=list)
    charts: list[ChartSpec] = Field(default_factory=list)
    filters: list[FilterSpec] = Field(default_factory=list)
    layout: list[LayoutItem] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_ids(self):
        ids = [v.id for v in [*self.kpis, *self.charts] if v.id]
        if len(ids) != len(set(ids)):
            raise ValueError("Les identifiants des visuels doivent être uniques.")
        return self


# ---- corps de requêtes API
class AnalyseRequest(BaseModel):
    sheet: str | None = None
    header_row: int | None = Field(default=None, ge=0)


class CreateDashboardRequest(BaseModel):
    staging_id: str
    name: str | None = Field(default=None, max_length=200)
    sheet: str | None = None
    header_row: int | None = Field(default=None, ge=0)


class RenameRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class ComputeRequest(BaseModel):
    filters: list[FilterSpec] = Field(default_factory=list)
    kpis: list[KpiSpec] | None = None          # None = ceux de la configuration enregistrée
    charts: list[ChartSpec] | None = None
    version_id: int | None = None


class FormulaRequest(BaseModel):
    formula: str = Field(max_length=500)
    version_id: int | None = None
