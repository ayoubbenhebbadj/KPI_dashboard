"""Cache mémoire des jeux de données préparés (lire/typer un gros .xls prend plusieurs secondes).

Clé = chemin + date de modification + feuille + ligne d'en-tête : un fichier modifié n'est jamais servi périmé.
"""
from __future__ import annotations

import threading
from collections import OrderedDict
from pathlib import Path

from app.core.errors import UserFacingError
from app.services.analysis_service import PreparedDataset, prepare_dataset

_MAX_ENTRIES = 6
_cache: "OrderedDict[tuple, PreparedDataset]" = OrderedDict()
_lock = threading.Lock()


def get_prepared(path: str | Path, sheet: str | None, header_row: int | None) -> PreparedDataset:
    p = Path(path)
    if not p.exists():
        raise UserFacingError("Le fichier source est introuvable sur le disque.")
    key = (str(p), p.stat().st_mtime_ns, sheet, header_row)
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    ds = prepare_dataset(p, sheet, header_row)       # hors verrou : calcul long
    with _lock:
        _cache[key] = ds
        while len(_cache) > _MAX_ENTRIES:
            _cache.popitem(last=False)
    return ds


def invalidate(path: str | Path) -> None:
    with _lock:
        for k in [k for k in _cache if k[0] == str(path)]:
            _cache.pop(k, None)


def rekey(old_path: str | Path, new_path: str | Path) -> None:
    """Le fichier a été déplacé (zone temporaire -> dossier du tableau de bord) : on conserve les
    données déjà calculées sous le nouveau chemin au lieu de relire tout le fichier."""
    new = Path(new_path)
    if not new.exists():
        return
    mtime = new.stat().st_mtime_ns
    with _lock:
        for k in [k for k in _cache if k[0] == str(old_path)]:
            ds = _cache.pop(k)
            _cache[(str(new), mtime, k[2], k[3])] = ds
