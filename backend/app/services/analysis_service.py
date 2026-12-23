"""Analyse générique d'un DataFrame : détection des types, profils de colonnes,
avertissements de qualité (en français) et pipeline complet `prepare_dataset`.

Aucune hypothèse métier : on ne devine ni « chiffre d'affaires » ni « quantité ».
Les valeurs invalides sont signalées, jamais supprimées : elles restent dans le fichier
d'origine, et deviennent « manquantes » uniquement dans la version typée utilisée pour
les calculs (et l'utilisateur en est averti).
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from app.core.config import (
    LOW_CARDINALITY_MAX, MAX_CATEGORIES, PREVIEW_ROWS, TYPE_MATCH_THRESHOLD,
)
from app.services.aggregation import allowed_aggregations
from app.services.cleaning_service import CleaningOperation, clean_dataframe
from app.services.excel_service import list_sheets, load_sheet
from app.utils.parsing import is_missing, normalize_key, parse_date, parse_number

KIND_LABELS_FR = {
    "numeric": "Numérique",
    "date": "Date",
    "categorical": "Catégorie",
    "text": "Texte libre",
    "identifier": "Identifiant",
    "empty": "Vide",
}

# Mots dans un nom de colonne qui signalent un identifiant (jamais à additionner).
_ID_TOKENS = {"id", "identifiant", "code", "ref", "reference", "numero", "num", "n°"}


@dataclass
class ColumnProfile:
    name: str
    kind: str
    kind_label: str
    n_rows: int
    n_missing: int
    missing_pct: float
    n_distinct: int
    low_cardinality: bool
    allowed_aggregations: list[str] = field(default_factory=list)   # règles fournies au frontend
    invalid_count: int = 0
    invalid_examples: list[str] = field(default_factory=list)
    sample_values: list = field(default_factory=list)
    stats: dict | None = None            # numérique : somme, moyenne, médiane, min, max...
    date_range: dict | None = None       # date : min, max


@dataclass
class QualityWarning:
    code: str
    severity: str                        # "info" | "warning"
    message: str
    column: str | None = None
    count: int = 0
    details: list[str] = field(default_factory=list)


@dataclass
class PreparedDataset:
    df: pd.DataFrame                     # version typée, utilisée pour tous les calculs
    profiles: list[ColumnProfile]
    operations: list[CleaningOperation]
    warnings: list[QualityWarning]
    meta: dict

    def report(self) -> dict:
        return {
            "meta": self.meta,
            "columns": [asdict(p) for p in self.profiles],
            "operations": [asdict(o) for o in self.operations],
            "warnings": [asdict(w) for w in self.warnings],
        }


# ----------------------------------------------------------------- helpers

def _json_safe(v):
    if is_missing(v):
        return None
    if isinstance(v, (pd.Timestamp, datetime, date)):
        return pd.Timestamp(v).strftime("%Y-%m-%d")
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return float(v)
    return v


json_safe = _json_safe


def _to_text(v) -> str:
    if isinstance(v, (float, np.floating)) and float(v).is_integer():
        return str(int(v))
    if isinstance(v, (datetime, date, pd.Timestamp)):
        return pd.Timestamp(v).strftime("%d/%m/%Y")
    return str(v)


def _has_id_hint(name: str) -> bool:
    tokens = set(re.split(r"[^a-z0-9°]+", normalize_key_keep_sep(name)))
    return bool(tokens & _ID_TOKENS)


def normalize_key_keep_sep(name: str) -> str:
    """Minuscules sans accents, séparateurs conservés (pour découper en mots)."""
    import unicodedata
    d = unicodedata.normalize("NFKD", name)
    return "".join(c for c in d if not unicodedata.combining(c)).casefold()


def _fmt_examples(items: list, limit: int = 3) -> str:
    return ", ".join(f"« {str(v)} »" for v in items[:limit])


# ------------------------------------------------------- column inference

def infer_column(name: str, series: pd.Series) -> tuple[ColumnProfile, pd.Series]:
    vals = series.tolist()
    n = len(vals)
    present = [(i, v) for i, v in enumerate(vals) if not is_missing(v)]
    n_present = len(present)
    n_missing = n - n_present

    def profile(kind, typed, invalid=None, **extra) -> ColumnProfile:
        invalid = invalid or []
        non_null = typed.dropna()
        n_distinct = int(non_null.nunique())
        samples = [_json_safe(v) for v in non_null.drop_duplicates().head(5).tolist()]
        return ColumnProfile(
            name=name, kind=kind, kind_label=KIND_LABELS_FR[kind], n_rows=n,
            n_missing=n_missing,
            missing_pct=round(100 * n_missing / n, 2) if n else 0.0,
            n_distinct=n_distinct,
            low_cardinality=0 < n_distinct <= LOW_CARDINALITY_MAX,
            allowed_aggregations=[] if kind == "empty" else allowed_aggregations(
                {"numeric": "numeric", "date": "date"}.get(kind, "text")),
            invalid_count=len(invalid),
            invalid_examples=[str(v) for _, v in invalid[:5]],
            sample_values=samples, **extra,
        )

    if n_present == 0:
        return profile("empty", pd.Series([None] * n, dtype=object)), pd.Series([None] * n, dtype=object)

    # 1) Dates déjà typées par Excel
    if all(isinstance(v, (datetime, date, pd.Timestamp, np.datetime64)) for _, v in present):
        ts = pd.Series(pd.to_datetime([None if is_missing(v) else parse_date(v) for v in vals]))
        return profile("date", ts, date_range=_date_range(ts)), ts

    # 2) Numérique
    parsed: dict[int, float] = {}
    invalid_num: list[tuple[int, object]] = []
    for i, v in present:
        try:
            parsed[i] = parse_number(v)
        except ValueError:
            invalid_num.append((i, v))
    if len(parsed) / n_present >= TYPE_MATCH_THRESHOLD:
        typed = pd.Series([parsed.get(i, np.nan) for i in range(n)], dtype="float64")
        all_int = bool(typed.dropna().map(float.is_integer).all())
        if _has_id_hint(name) and all_int:
            ident = typed.map(lambda x: None if pd.isna(x) else str(int(x)))
            return profile("identifier", ident, invalid_num), ident
        return profile("numeric", typed, invalid_num, stats=_numeric_stats(typed)), typed

    # 3) Date en texte
    # Garde-fou de performance : on ne tente la conversion complète que si un échantillon
    # régulier (50 valeurs réparties sur toute la colonne) ressemble majoritairement à des dates.
    step = max(1, n_present // 50)
    probe = [v for _, v in present[::step]][:50]
    ok_probe = 0
    for v in probe:
        try:
            parse_date(v)
            ok_probe += 1
        except ValueError:
            pass
    looks_like_dates = ok_probe / len(probe) >= 0.5

    parsed_dates: dict[int, pd.Timestamp] = {}
    invalid_dates: list[tuple[int, object]] = []
    for i, v in (present if looks_like_dates else []):
        try:
            parsed_dates[i] = parse_date(v)
        except ValueError:
            invalid_dates.append((i, v))
    if looks_like_dates and len(parsed_dates) / n_present >= TYPE_MATCH_THRESHOLD:
        ts = pd.Series(pd.to_datetime([parsed_dates.get(i, pd.NaT) for i in range(n)]))
        return profile("date", ts, invalid_dates, date_range=_date_range(ts)), ts

    # 4) Texte / catégorie / identifiant
    text = pd.Series([None if is_missing(v) else _to_text(v) for v in vals], dtype=object)
    n_distinct = int(text.nunique())
    unique_ratio = n_distinct / n_present
    if _has_id_hint(name) or (unique_ratio >= 0.9 and n_present >= 20):
        kind = "identifier"
    elif n_distinct <= MAX_CATEGORIES or unique_ratio <= 0.05:
        kind = "categorical"
    else:
        kind = "text"
    return profile(kind, text), text


def _numeric_stats(s: pd.Series) -> dict:
    x = s.dropna()
    return {
        "sum": float(x.sum()), "mean": float(x.mean()), "median": float(x.median()),
        "min": float(x.min()), "max": float(x.max()),
        "negatives": int((x < 0).sum()), "zeros": int((x == 0).sum()),
    }


def _date_range(ts: pd.Series) -> dict | None:
    x = ts.dropna()
    if x.empty:
        return None
    return {"min": x.min().strftime("%Y-%m-%d"), "max": x.max().strftime("%Y-%m-%d")}


# ------------------------------------------------------- quality warnings

def build_warnings(raw_clean: pd.DataFrame, typed: pd.DataFrame,
                   profiles: list[ColumnProfile]) -> list[QualityWarning]:
    warnings: list[QualityWarning] = []

    dup = int(typed.duplicated().sum())
    if dup:
        warnings.append(QualityWarning(
            "duplicate_rows", "warning",
            f"{dup} ligne(s) en double détectée(s). Elles n'ont PAS été supprimées.", None, dup))

    for p in profiles:
        col = p.name
        if p.kind == "empty":
            warnings.append(QualityWarning("empty_column", "warning", f"La colonne « {col} » est entièrement vide.", col, p.n_rows))
            continue
        if p.n_missing:
            sev = "warning" if p.missing_pct >= 20 else "info"
            warnings.append(QualityWarning(
                "missing_values", sev,
                f"La colonne « {col} » contient {p.n_missing} valeur(s) manquante(s) ({str(p.missing_pct).replace('.', ',')} %).",
                col, p.n_missing))
        if p.invalid_count:
            what = "non numériques" if p.kind in ("numeric", "identifier") else "non reconnues comme des dates"
            warnings.append(QualityWarning(
                "invalid_values", "warning",
                f"La colonne « {col} » contient {p.invalid_count} valeur(s) {what} "
                f"(exemples : {_fmt_examples(p.invalid_examples)}). Elles sont ignorées dans les calculs "
                "mais conservées dans le fichier d'origine.",
                col, p.invalid_count, p.invalid_examples))
        if p.kind == "numeric" and p.stats and p.stats["negatives"]:
            warnings.append(QualityWarning(
                "negative_values", "info",
                f"La colonne « {col} » contient {p.stats['negatives']} valeur(s) négative(s).",
                col, p.stats["negatives"]))
        if p.n_distinct == 1 and p.n_rows > 1 and p.n_missing == 0:
            warnings.append(QualityWarning(
                "constant_column", "info", f"La colonne « {col} » contient une seule valeur distincte.", col, 1))

        # Types mélangés (ex. identifiants tantôt numériques, tantôt textuels)
        if p.kind in ("categorical", "text", "identifier"):
            present = [v for v in raw_clean[col].tolist() if not is_missing(v)]
            has_num = any(isinstance(v, (int, float, np.number)) and not isinstance(v, bool) for v in present)
            has_str = any(isinstance(v, str) for v in present)
            if has_num and has_str:
                warnings.append(QualityWarning(
                    "mixed_types", "info",
                    f"La colonne « {col} » mélange des nombres et du texte ; elle est traitée comme du texte.", col))

        # Valeurs quasi identiques (casse / accents / ponctuation)
        if p.kind in ("categorical", "text") and p.n_distinct <= 5000:
            groups: dict[str, set[str]] = {}
            for v in typed[col].dropna().unique():
                groups.setdefault(normalize_key(v), set()).add(v)
            similar = [sorted(g) for g in groups.values() if len(g) > 1]
            if similar:
                examples = [" / ".join(f"« {x} »" for x in g[:4]) for g in similar[:5]]
                warnings.append(QualityWarning(
                    "inconsistent_categories", "warning",
                    f"La colonne « {col} » contient {len(similar)} groupe(s) de valeurs qui ne diffèrent que par "
                    "la casse, les accents ou la ponctuation. Aucune fusion automatique n'a été faite.",
                    col, len(similar), examples))
    return warnings


# ------------------------------------------------------------ pipeline

def infer_types(df: pd.DataFrame) -> tuple[pd.DataFrame, list[ColumnProfile]]:
    typed_cols, profiles = {}, []
    for name in df.columns:
        prof, typed = infer_column(name, df[name])
        typed.index = df.index
        typed_cols[name] = typed
        profiles.append(prof)
    return pd.DataFrame(typed_cols, index=df.index), profiles


def prepare_dataset(path: str | Path, sheet: str | None = None,
                    header_row: int | None = None) -> PreparedDataset:
    sheets = list_sheets(path)
    loaded = load_sheet(path, sheet, header_row)
    cleaning = clean_dataframe(loaded.df)
    typed, profiles = infer_types(cleaning.df)
    warnings = build_warnings(cleaning.df, typed, profiles)

    operations = [CleaningOperation(n.code, n.message, n.column, n.count) for n in loaded.notes]
    operations += cleaning.operations
    meta = {
        "file_name": Path(path).name,
        "sheets": sheets,
        "sheet": loaded.sheet,
        "header_row": loaded.header_row,
        "n_rows": int(len(typed)),
        "n_columns": int(typed.shape[1]),
        "duplicate_rows": int(typed.duplicated().sum()),
    }
    return PreparedDataset(typed, profiles, operations, warnings, meta)


def preview_records(df: pd.DataFrame, limit: int = PREVIEW_ROWS) -> list[dict]:
    """Aperçu JSON-compatible (NaN -> null, dates -> AAAA-MM-JJ)."""
    return [{k: _json_safe(v) for k, v in row.items()} for row in df.head(limit).to_dict("records")]
