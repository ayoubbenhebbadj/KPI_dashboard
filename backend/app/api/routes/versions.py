from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_dash
from app.database.db import get_session
from app.models.orm import Dashboard
from app.services import dashboard_service as svc
from app.services import storage_service

router = APIRouter(prefix="/api/dashboards/{dashboard_id}/versions", tags=["Versions"])


class CurrentVersion(BaseModel):
    version_id: int


@router.get("")
def lister(d: Dashboard = Depends(get_dash)):
    return [svc.serialize_version(v, d.current_version_id) for v in d.versions]


@router.post("", status_code=201)
def ajouter(file: UploadFile = File(...), mode: str = Form("replace"), keep_previous: bool = Form(True),
            sheet: str | None = Form(None), header_row: int | None = Form(None),
            d: Dashboard = Depends(get_dash), db: Session = Depends(get_session)):
    """Mode « replace » : remplace les données, conserve la configuration (et l'ancienne version si
    keep_previous). Mode « history » : conserve toutes les versions."""
    staging_id = storage_service.save_upload_to_staging(file.file, file.filename or "")
    try:
        v, issues = svc.add_version(db, d, staging_id, mode, keep_previous, sheet, header_row)
    except Exception:
        try:
            storage_service.delete_file(storage_service.staging_file(staging_id)[0])
        except Exception:
            pass
        raise
    return {"version": svc.serialize_version(v, d.current_version_id), "config_issues": issues,
            "dashboard": svc.serialize_dashboard(d, with_config=False)}


@router.put("/courante")
def basculer(body: CurrentVersion, d: Dashboard = Depends(get_dash), db: Session = Depends(get_session)):
    issues = svc.set_current_version(db, d, body.version_id)
    return {"config_issues": issues, "dashboard": svc.serialize_dashboard(d, with_config=False)}


@router.delete("/{version_id}", status_code=204)
def supprimer(version_id: int, d: Dashboard = Depends(get_dash), db: Session = Depends(get_session)):
    svc.delete_version(db, d, version_id)
