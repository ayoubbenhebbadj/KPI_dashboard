from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_dash
from app.models.orm import Dashboard
from app.services import dashboard_service as svc
from app.services.filter_service import column_domain

router = APIRouter(prefix="/api/dashboards/{dashboard_id}", tags=["Filtres"])


@router.get("/colonnes/domaine")
def domaine(column: str = Query(...), search: str | None = None, limit: int = Query(200, ge=1, le=1000),
            version_id: int | None = None, d: Dashboard = Depends(get_dash)):
    """Valeurs / bornes proposables pour construire un filtre sur cette colonne.
    Le nom de colonne est un paramètre de requête (et non de chemin) car il peut contenir « / », « ? », « # »."""
    return column_domain(svc.load_dataset(d, version_id).df, column, search, limit)
