from __future__ import annotations

from fastapi import APIRouter

from app.schemas.specs import AGGREGATION_LABELS_FR
from app.services.analysis_service import KIND_LABELS_FR

router = APIRouter(prefix="/api", tags=["Méta"])

CHART_TYPE_LABELS_FR = {
    "bar": "Barres", "line": "Courbe", "area": "Aires", "pie": "Secteurs", "donut": "Anneau",
    "histogram": "Histogramme", "scatter": "Nuage de points", "table": "Tableau",
}
GRANULARITY_LABELS_FR = {"jour": "Jour", "mois": "Mois", "trimestre": "Trimestre", "annee": "Année"}


@router.get("/meta")
def meta():
    """Libellés français et règles communes ; le frontend n'a rien à deviner."""
    return {"aggregations": AGGREGATION_LABELS_FR, "chart_types": CHART_TYPE_LABELS_FR,
            "granularities": GRANULARITY_LABELS_FR, "column_kinds": KIND_LABELS_FR}
