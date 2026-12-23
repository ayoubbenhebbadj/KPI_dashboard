from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_dash
from app.models.orm import Dashboard
from app.schemas.specs import ComputeRequest, DashboardConfig, FormulaRequest
from app.services import dashboard_service as svc
from app.services.compute_service import check_config, compute_all
from app.services.formula_service import validate_formula

router = APIRouter(prefix="/api/dashboards/{dashboard_id}", tags=["Calculs"])


def _run(d: Dashboard, body: ComputeRequest, kpis: bool, charts: bool) -> dict:
    ds = svc.load_dataset(d, body.version_id)
    cfg = DashboardConfig.model_validate(d.config)
    k = (body.kpis if body.kpis is not None else cfg.kpis) if kpis else []
    c = (body.charts if body.charts is not None else cfg.charts) if charts else []
    result = compute_all(ds.df, k, c, body.filters)
    result["config_issues"] = check_config(d.config, ds.df)
    return result


@router.post("/calculer")
def calculer_tout(body: ComputeRequest, d: Dashboard = Depends(get_dash)):
    """KPI + graphiques avec les MÊMES filtres, en un seul appel (cohérence garantie)."""
    return _run(d, body, kpis=True, charts=True)


@router.post("/kpis/calculer")
def calculer_kpis(body: ComputeRequest, d: Dashboard = Depends(get_dash)):
    return _run(d, body, kpis=True, charts=False)


@router.post("/charts/calculer")
def calculer_graphiques(body: ComputeRequest, d: Dashboard = Depends(get_dash)):
    return _run(d, body, kpis=False, charts=True)


@router.post("/formules/valider")
def valider_formule(body: FormulaRequest, d: Dashboard = Depends(get_dash)):
    ds = svc.load_dataset(d, body.version_id)
    return {"valide": True, "colonnes": validate_formula(body.formula, ds.df)}
