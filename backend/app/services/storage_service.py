"""Stockage local des fichiers Excel. Les fichiers originaux ne sont JAMAIS modifiés."""
from __future__ import annotations

import json
import re
import shutil
import time
import uuid
from pathlib import Path

from app.core.config import MAX_UPLOAD_MB, SUPPORTED_EXTENSIONS, UPLOAD_DIR
from app.core.errors import UserFacingError

STAGING_DIR = UPLOAD_DIR / "_staging"
_ID_RE = re.compile(r"^[0-9a-f]{32}$")


def save_upload_to_staging(fileobj, filename: str) -> str:
    """Enregistre le fichier téléversé en zone temporaire. Retourne l'identifiant de staging."""
    ext = Path(filename or "").suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UserFacingError(f"Format de fichier non supporté : « {ext or 'inconnu'} ». "
                              "Formats acceptés : .xlsx, .xlsm, .xls.")
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    cleanup_staging()
    staging_id = uuid.uuid4().hex
    dest = STAGING_DIR / f"{staging_id}{ext}"
    limit, size = MAX_UPLOAD_MB * 1024 * 1024, 0
    with open(dest, "wb") as out:
        while chunk := fileobj.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                out.close()
                dest.unlink(missing_ok=True)
                raise UserFacingError(f"Fichier trop volumineux (maximum {MAX_UPLOAD_MB} Mo).")
            out.write(chunk)
    if size == 0:
        dest.unlink(missing_ok=True)
        raise UserFacingError("Le fichier téléversé est vide.")
    (STAGING_DIR / f"{staging_id}.json").write_text(
        json.dumps({"original_filename": Path(filename).name}), encoding="utf-8")
    return staging_id


def staging_file(staging_id: str) -> tuple[Path, str]:
    """(chemin, nom d'origine). L'identifiant est validé (pas de traversée de répertoire)."""
    if not _ID_RE.match(staging_id or ""):
        raise UserFacingError("Identifiant de fichier temporaire invalide.")
    matches = [p for p in STAGING_DIR.glob(f"{staging_id}.*") if p.suffix != ".json"]
    if not matches:
        raise UserFacingError("Le fichier temporaire a expiré ou n'existe pas. Veuillez le téléverser à nouveau.")
    meta = STAGING_DIR / f"{staging_id}.json"
    name = json.loads(meta.read_text(encoding="utf-8"))["original_filename"] if meta.exists() else matches[0].name
    return matches[0], name


def move_to_dashboard(staging_id: str, dashboard_id: int) -> tuple[Path, str]:
    src, original = staging_file(staging_id)
    dest_dir = UPLOAD_DIR / str(dashboard_id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{uuid.uuid4().hex}{src.suffix.lower()}"
    shutil.move(str(src), dest)
    (STAGING_DIR / f"{staging_id}.json").unlink(missing_ok=True)
    return dest, original


def delete_file(path: str | Path) -> None:
    Path(path).unlink(missing_ok=True)


def delete_dashboard_dir(dashboard_id: int) -> None:
    shutil.rmtree(UPLOAD_DIR / str(dashboard_id), ignore_errors=True)


def cleanup_staging(max_age_hours: float = 24) -> None:
    if not STAGING_DIR.exists():
        return
    limit = time.time() - max_age_hours * 3600
    for p in STAGING_DIR.iterdir():
        try:
            if p.stat().st_mtime < limit:
                p.unlink()
        except OSError:
            pass
