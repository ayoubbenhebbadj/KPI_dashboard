from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_dash
from app.database.db import get_session
from app.models.orm import Dashboard
from app.schemas.specs import CreateDashboardRequest, DashboardConfig, RenameRequest
from app.services import dashboard_service as svc

router = APIRouter(prefix="/api/dashboards", tags=["Tableaux de bord"])


@router.get("")
def lister(db: Session = Depends(get_session)):
    return [svc.serialize_dashboard(d, with_config=False) for d in svc.list_dashboards(db)]


@router.post("", status_code=201)
def creer(body: CreateDashboardRequest, db: Session = Depends(get_session)):
    d = svc.create_dashboard(db, body.staging_id, body.name, body.sheet, body.header_row)
    return svc.serialize_dashboard(d)


@router.get("/{dashboard_id}")
def ouvrir(d: Dashboard = Depends(get_dash)):
    return svc.serialize_dashboard(d)


@router.patch("/{dashboard_id}")
def renommer(body: RenameRequest, d: Dashboard = Depends(get_dash), db: Session = Depends(get_session)):
    return svc.serialize_dashboard(svc.rename(db, d, body.name))


@router.put("/{dashboard_id}/config")
def enregistrer_config(config: DashboardConfig, d: Dashboard = Depends(get_dash),
                       db: Session = Depends(get_session)):
    return svc.serialize_dashboard(svc.save_config(db, d, config))


@router.delete("/{dashboard_id}", status_code=204)
def supprimer(d: Dashboard = Depends(get_dash), db: Session = Depends(get_session)):
    svc.delete_dashboard(db, d)
