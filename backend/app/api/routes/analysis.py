from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_dash
from app.models.orm import Dashboard
from app.schemas.specs import ChartSpec
from app.services import dashboard_service as svc
from app.services.chart_service import compute_chart
from app.services.suggestion_service import suggest

router = APIRouter(prefix="/api/dashboards/{dashboard_id}", tags=["Analyse"])


@router.get("/analyse")
def analyse(version_id: int | None = None, d: Dashboard = Depends(get_dash)):
    """Colonnes, types, valeurs manquantes, avertissements de qualité, opérations de nettoyage."""
    return svc.load_dataset(d, version_id).report()


@router.get("/apercu")
def apercu(offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500),
           sort_by: str | None = None, descending: bool = False,
           version_id: int | None = None, d: Dashboard = Depends(get_dash)):
    """Données nettoyées, paginées (pour que l'utilisateur puisse les vérifier)."""
    ds = svc.load_dataset(d, version_id)
    spec = ChartSpec(type="table", title="Aperçu", offset=offset, limit=limit,
                     sort_by=sort_by, descending=descending)
    return compute_chart(ds.df, spec)


@router.get("/suggestions")
def suggestions(version_id: int | None = None, d: Dashboard = Depends(get_dash)):
    ds = svc.load_dataset(d, version_id)
    return suggest(ds.df, ds.profiles)
