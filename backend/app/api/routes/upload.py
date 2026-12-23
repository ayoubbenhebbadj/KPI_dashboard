"""Téléversement en deux temps : 1) analyse + aperçu (zone temporaire), 2) création du tableau de bord."""
from __future__ import annotations

from fastapi import APIRouter, File, UploadFile

from app.schemas.specs import AnalyseRequest
from app.services import dashboard_service, dataset_cache, storage_service

router = APIRouter(prefix="/api/fichiers", tags=["Fichiers"])


@router.post("")
def televerser(file: UploadFile = File(...)):
    """Enregistre le fichier en zone temporaire et retourne l'analyse de la première feuille."""
    staging_id = storage_service.save_upload_to_staging(file.file, file.filename or "")
    path, original = storage_service.staging_file(staging_id)
    try:
        ds = dataset_cache.get_prepared(path, None, None)
    except Exception:
        storage_service.delete_file(path)         # fichier illisible : on ne le garde pas
        raise
    return {"staging_id": staging_id, "original_filename": original, **dashboard_service.describe(ds)}


@router.post("/{staging_id}/analyser")
def reanalyser(staging_id: str, body: AnalyseRequest):
    """Ré-analyse avec une autre feuille ou une autre ligne d'en-tête."""
    path, original = storage_service.staging_file(staging_id)
    ds = dataset_cache.get_prepared(path, body.sheet, body.header_row)
    return {"staging_id": staging_id, "original_filename": original, **dashboard_service.describe(ds)}
