from __future__ import annotations

from fastapi import Depends
from sqlalchemy.orm import Session

from app.database.db import get_session
from app.models.orm import Dashboard
from app.services import dashboard_service


def get_dash(dashboard_id: int, db: Session = Depends(get_session)) -> Dashboard:
    return dashboard_service.get_dashboard(db, dashboard_id)
