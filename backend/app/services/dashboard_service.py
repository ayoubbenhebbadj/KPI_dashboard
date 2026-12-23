"""Tableaux de bord et versions de fichiers. Un tableau de bord = un fichier Excel indépendant."""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import UserFacingError
from app.models.orm import Dashboard, FileVersion
from app.schemas.specs import DashboardConfig
from app.services import dataset_cache, storage_service
from app.services.analysis_service import PreparedDataset
from app.services.compute_service import check_config
from app.services.suggestion_service import default_config


class NotFound(UserFacingError):
    pass


# ------------------------------------------------------------------ lecture
def get_dashboard(db: Session, dashboard_id: int) -> Dashboard:
    d = db.get(Dashboard, dashboard_id)
    if not d:
        raise NotFound("Tableau de bord introuvable.")
    return d


def list_dashboards(db: Session) -> list[Dashboard]:
    return list(db.scalars(select(Dashboard).order_by(Dashboard.updated_at.desc())))


def get_version(d: Dashboard, version_id: int | None = None) -> FileVersion:
    vid = version_id or d.current_version_id
    for v in d.versions:
        if v.id == vid:
            return v
    raise NotFound("Version du fichier introuvable.")


def load_dataset(d: Dashboard, version_id: int | None = None) -> PreparedDataset:
    v = get_version(d, version_id)
    return dataset_cache.get_prepared(v.stored_path, v.sheet_name, v.header_row)


def serialize_version(v: FileVersion, current_id: int | None) -> dict:
    return {"id": v.id, "original_filename": v.original_filename, "sheet_name": v.sheet_name,
            "header_row": v.header_row, "n_rows": v.n_rows, "n_columns": v.n_columns,
            "uploaded_at": v.uploaded_at.isoformat(), "is_current": v.id == current_id}


def serialize_dashboard(d: Dashboard, with_config: bool = True) -> dict:
    out = {"id": d.id, "name": d.name, "update_mode": d.update_mode,
           "created_at": d.created_at.isoformat(), "updated_at": d.updated_at.isoformat(),
           "current_version_id": d.current_version_id,
           "versions": [serialize_version(v, d.current_version_id) for v in d.versions]}
    cur = next((v for v in d.versions if v.id == d.current_version_id), None)
    out["file_name"] = cur.original_filename if cur else None
    if with_config:
        out["config"] = d.config
    return out


# ------------------------------------------------------------------ création
def create_dashboard(db: Session, staging_id: str, name: str | None,
                     sheet: str | None, header_row: int | None) -> Dashboard:
    path, original = storage_service.staging_file(staging_id)
    ds = dataset_cache.get_prepared(path, sheet, header_row)       # valide le fichier avant tout
    d = Dashboard(name=(name or Path(original).stem).strip() or "Sans titre",
                  config=default_config(ds.df, ds.profiles), update_mode="replace")
    db.add(d)
    db.flush()
    final, original = storage_service.move_to_dashboard(staging_id, d.id)
    dataset_cache.rekey(path, final)
    v = FileVersion(dashboard_id=d.id, original_filename=original, stored_path=str(final),
                    sheet_name=ds.meta["sheet"], header_row=ds.meta["header_row"],
                    n_rows=ds.meta["n_rows"], n_columns=ds.meta["n_columns"])
    db.add(v)
    db.flush()
    d.current_version_id = v.id
    db.commit()
    db.refresh(d)
    return d


# -------------------------------------------------------------- modification
def rename(db: Session, d: Dashboard, name: str) -> Dashboard:
    d.name = name.strip()
    db.commit()
    return d


def save_config(db: Session, d: Dashboard, config: DashboardConfig) -> Dashboard:
    d.config = config.model_dump(mode="json")        # nouvel objet : SQLAlchemy détecte le changement
    db.commit()
    return d


def delete_dashboard(db: Session, d: Dashboard) -> None:
    for v in d.versions:
        dataset_cache.invalidate(v.stored_path)
    storage_service.delete_dashboard_dir(d.id)
    db.delete(d)
    db.commit()


# ------------------------------------------------------------------ versions
def add_version(db: Session, d: Dashboard, staging_id: str, mode: str, keep_previous: bool,
                sheet: str | None, header_row: int | None) -> tuple[FileVersion, list[dict]]:
    """Mode « replace » : la nouvelle version devient courante (l'ancienne est conservée si
    keep_previous). Mode « history » : toutes les versions sont conservées, on peut basculer.
    La configuration n'est JAMAIS modifiée ; les incohérences éventuelles sont renvoyées."""
    if mode not in ("replace", "history"):
        raise UserFacingError("Mode de mise à jour inconnu (attendu : « replace » ou « history »).")
    path, original = storage_service.staging_file(staging_id)
    if sheet is None:                                # on réutilise la feuille actuelle si elle existe encore
        from app.services.excel_service import list_sheets
        current = get_version(d) if d.current_version_id else None
        names = list_sheets(path)
        sheet = current.sheet_name if current and current.sheet_name in names else None
    ds = dataset_cache.get_prepared(path, sheet, header_row)
    old = get_version(d) if d.current_version_id else None

    final, original = storage_service.move_to_dashboard(staging_id, d.id)
    dataset_cache.rekey(path, final)
    v = FileVersion(dashboard_id=d.id, original_filename=original, stored_path=str(final),
                    sheet_name=ds.meta["sheet"], header_row=ds.meta["header_row"],
                    n_rows=ds.meta["n_rows"], n_columns=ds.meta["n_columns"])
    db.add(v)
    db.flush()
    d.current_version_id = v.id
    d.update_mode = mode
    if mode == "replace" and old and not keep_previous:
        dataset_cache.invalidate(old.stored_path)
        storage_service.delete_file(old.stored_path)
        db.delete(old)
    db.commit()
    db.refresh(d)
    new_ds = dataset_cache.get_prepared(v.stored_path, v.sheet_name, v.header_row)
    return v, check_config(d.config, new_ds.df)


def set_current_version(db: Session, d: Dashboard, version_id: int) -> list[dict]:
    v = get_version(d, version_id)
    d.current_version_id = v.id
    db.commit()
    ds = dataset_cache.get_prepared(v.stored_path, v.sheet_name, v.header_row)
    return check_config(d.config, ds.df)


def delete_version(db: Session, d: Dashboard, version_id: int) -> None:
    v = get_version(d, version_id)
    if len(d.versions) == 1:
        raise UserFacingError("Impossible de supprimer la seule version : supprimez plutôt le tableau de bord.")
    dataset_cache.invalidate(v.stored_path)
    storage_service.delete_file(v.stored_path)
    was_current = v.id == d.current_version_id
    db.delete(v)
    db.flush()
    if was_current:
        d.current_version_id = max(x.id for x in d.versions if x.id != version_id)
    db.commit()


# ------------------------------------------------------------ présentation
def describe(ds: PreparedDataset, preview_rows: int = 50) -> dict:
    """Rapport d'analyse + aperçu des données nettoyées (affiché avant la génération du tableau de bord)."""
    from app.services.analysis_service import preview_records
    return {"report": ds.report(),
            "preview": {"columns": list(ds.df.columns), "rows": preview_records(ds.df, preview_rows)}}
