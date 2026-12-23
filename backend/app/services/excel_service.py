"""Lecture générique de fichiers Excel (.xlsx, .xlsm, .xls).

Ne suppose rien sur la structure : détecte la ligne d'en-tête, gère les colonnes sans nom
ou en double, ignore uniquement les lignes/colonnes TOTALEMENT vides. Le fichier source
n'est jamais modifié.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from app.core.config import HEADER_SCAN_ROWS, SUPPORTED_EXTENSIONS
from app.core.errors import UserFacingError
from app.utils.parsing import is_missing, parse_number


class ExcelReadError(UserFacingError):
    """Erreur de lecture, message en français destiné à l'utilisateur."""


@dataclass
class LoadNote:
    code: str
    message: str
    count: int = 0
    column: str | None = None


@dataclass
class LoadedSheet:
    df: pd.DataFrame
    sheet: str
    header_row: int                      # index 0-based dans la feuille brute
    notes: list[LoadNote] = field(default_factory=list)


def _engine(path: str | Path) -> str:
    ext = Path(path).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ExcelReadError(
            f"Format de fichier non supporté : « {ext or 'inconnu'} ». "
            "Formats acceptés : .xlsx, .xlsm, .xls."
        )
    return "xlrd" if ext == ".xls" else "openpyxl"


def list_sheets(path: str | Path) -> list[str]:
    try:
        with pd.ExcelFile(path, engine=_engine(path)) as xls:
            return list(xls.sheet_names)
    except ExcelReadError:
        raise
    except Exception as exc:  # fichier corrompu, protégé, etc.
        raise ExcelReadError(
            "Impossible de lire le fichier Excel (fichier corrompu, protégé par mot de passe "
            "ou format invalide)."
        ) from exc


def read_raw_sheet(path: str | Path, sheet: str) -> pd.DataFrame:
    """Lit la feuille sans en-tête et sans conversion (les textes « NA », « N/A » restent des textes)."""
    try:
        return pd.read_excel(
            path, sheet_name=sheet, header=None, dtype=object,
            engine=_engine(path), keep_default_na=False, na_values=[],
        )
    except ExcelReadError:
        raise
    except ValueError as exc:
        raise ExcelReadError(f"Feuille introuvable : « {sheet} ».") from exc
    except Exception as exc:
        raise ExcelReadError("Impossible de lire la feuille Excel sélectionnée.") from exc


def _is_blank(value) -> bool:
    return is_missing(value) or (isinstance(value, str) and value.strip() == "")


def _is_label(value) -> bool:
    """Texte non vide qui n'est pas un nombre (candidat nom de colonne)."""
    if _is_blank(value) or not isinstance(value, str):
        return False
    try:
        parse_number(value)
        return False
    except ValueError:
        return True


def detect_header_row(raw: pd.DataFrame, max_scan: int = HEADER_SCAN_ROWS) -> int:
    """Première ligne « dense » en libellés texte parmi les premières lignes.

    Gère les fichiers exportés avec des lignes de titre au-dessus de l'en-tête.
    """
    if raw.empty:
        return 0
    scan = raw.head(max_scan)
    filled = [sum(not _is_blank(v) for v in row) for row in scan.itertuples(index=False)]
    max_filled = max(filled)
    if max_filled == 0:
        return 0
    for idx, row in enumerate(scan.itertuples(index=False)):
        if filled[idx] >= 0.6 * max_filled:
            labels = sum(_is_label(v) for v in row)
            if filled[idx] and labels / filled[idx] >= 0.6:
                return idx
    return 0


def load_sheet(path: str | Path, sheet: str | None = None, header_row: int | None = None) -> LoadedSheet:
    sheets = list_sheets(path)
    if not sheets:
        raise ExcelReadError("Le fichier Excel ne contient aucune feuille.")
    sheet = sheet or sheets[0]
    if sheet not in sheets:
        raise ExcelReadError(f"Feuille introuvable : « {sheet} ».")

    raw = read_raw_sheet(path, sheet)
    if raw.empty:
        raise ExcelReadError(f"La feuille « {sheet} » est vide.")

    notes: list[LoadNote] = []
    detected = header_row is None
    header_row = detect_header_row(raw) if detected else header_row
    if header_row >= len(raw):
        raise ExcelReadError("La ligne d'en-tête indiquée dépasse la taille de la feuille.")
    if header_row > 0:
        notes.append(LoadNote(
            "header_detected",
            f"{'Ligne d’en-tête détectée' if detected else 'Ligne d’en-tête choisie'} : ligne "
            f"{header_row + 1} ({header_row} ligne(s) au-dessus ignorée(s)).",
            header_row,
        ))

    # Noms de colonnes : vides -> Colonne_N ; doublons -> suffixe (2), (3)...
    names: list[str] = []
    seen: dict[str, int] = {}
    unnamed = duplicated = 0
    for i, value in enumerate(raw.iloc[header_row].tolist()):
        name = "" if _is_blank(value) else str(value).strip()
        if not name:
            name, unnamed = f"Colonne_{i + 1}", unnamed + 1
        if name in seen:
            seen[name] += 1
            name, duplicated = f"{name} ({seen[name]})", duplicated + 1
        else:
            seen[name] = 1
        names.append(name)
    if unnamed:
        notes.append(LoadNote("unnamed_columns", f"{unnamed} colonne(s) sans nom ont reçu un nom automatique (Colonne_N).", unnamed))
    if duplicated:
        notes.append(LoadNote("duplicate_column_names", f"{duplicated} nom(s) de colonne en double ont été numérotés.", duplicated))

    data = raw.iloc[header_row + 1:].copy()
    data.columns = names
    data = data.reset_index(drop=True)

    blank = data.map(_is_blank)
    empty_rows = int(blank.all(axis=1).sum())
    if empty_rows:
        data = data.loc[~blank.all(axis=1)].reset_index(drop=True)
        notes.append(LoadNote("empty_rows_ignored", f"{empty_rows} ligne(s) entièrement vide(s) ignorée(s).", empty_rows))

    if data.empty:
        raise ExcelReadError(f"La feuille « {sheet} » ne contient aucune ligne de données sous l'en-tête.")

    # Colonnes entièrement vides ET sans nom d'origine : sans intérêt, on les retire.
    blank = data.map(_is_blank)
    drop = [c for c in data.columns if c.startswith("Colonne_") and blank[c].all()]
    if drop:
        data = data.drop(columns=drop)
        notes.append(LoadNote("empty_columns_ignored", f"{len(drop)} colonne(s) sans nom et entièrement vide(s) ignorée(s).", len(drop)))

    return LoadedSheet(df=data, sheet=sheet, header_row=header_row, notes=notes)
