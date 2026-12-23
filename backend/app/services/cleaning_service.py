"""Nettoyage léger et conservateur.

Ce que fait ce module : supprime les espaces superflus (début/fin/doubles/tabulations/
insécables) et convertit les textes vides en valeurs manquantes.
Ce qu'il ne fait JAMAIS : supprimer des lignes, remplir des valeurs manquantes, changer la
casse, corriger des fautes. Chaque modification est comptée et rapportée en français.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from app.utils.parsing import clean_text_value, is_missing


@dataclass
class CleaningOperation:
    code: str
    message: str
    column: str | None = None
    count: int = 0


@dataclass
class CleaningResult:
    df: pd.DataFrame
    operations: list[CleaningOperation] = field(default_factory=list)


def clean_dataframe(df: pd.DataFrame) -> CleaningResult:
    """Retourne une COPIE nettoyée ; le DataFrame d'entrée n'est pas modifié."""
    out = df.copy()
    operations: list[CleaningOperation] = []

    for col in out.columns:
        values = out[col].tolist()
        cleaned: list = []
        trimmed = emptied = 0
        for v in values:
            if is_missing(v):
                cleaned.append(None)
            elif isinstance(v, str):
                c = clean_text_value(v)
                if c == "":
                    cleaned.append(None)
                    emptied += 1
                else:
                    if c != v:
                        trimmed += 1
                    cleaned.append(c)
            else:
                cleaned.append(v)
        out[col] = pd.Series(cleaned, index=out.index, dtype=object)

        if trimmed:
            operations.append(CleaningOperation(
                "whitespace_trimmed",
                f"Espaces superflus supprimés dans {trimmed} cellule(s) de la colonne « {col} ».",
                col, trimmed))
        if emptied:
            operations.append(CleaningOperation(
                "blank_to_missing",
                f"{emptied} cellule(s) ne contenant que des espaces dans la colonne « {col} » "
                "ont été considérées comme vides.",
                col, emptied))
    return CleaningResult(df=out, operations=operations)
