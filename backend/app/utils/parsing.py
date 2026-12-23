"""Fonctions de parsing sûres : nombres et dates au format français, texte normalisé.

Règles de conservation : aucune fonction ici ne devine en silence. Une valeur non
convertible lève ValueError ; l'appelant décide comment la signaler à l'utilisateur.
"""
from __future__ import annotations

import math
import re
import unicodedata
from datetime import date, datetime

import numpy as np
import pandas as pd

_WS_RE = re.compile(r"\s+")
_INVISIBLE_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff]")
_CURRENCY_RE = re.compile(r"(€|\$|\bDZD\b|\bDA\b|\bEUR\b)", re.IGNORECASE)
_PLAIN_NUM_RE = re.compile(r"^[+-]?\d+(\.\d+)?([eE][+-]?\d+)?$")
_THOUSANDS_DOT_RE = re.compile(r"^[+-]?\d{1,3}(\.\d{3})+$")
_THOUSANDS_COMMA_RE = re.compile(r"^[+-]?\d{1,3}(,\d{3})+$")

# Pré-filtre rapide : une chaîne qui n'a pas la forme d'une date n'est même pas essayée avec strptime.
_DATE_SHAPE_RE = re.compile(r"^\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}([ T]\d{1,2}:\d{2}(:\d{2})?)?$")

_DATE_FORMATS = (
    "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d", "%d/%m/%y",
    "%d/%m/%Y %H:%M", "%d/%m/%Y %H:%M:%S",
    "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S",
)


def is_missing(value) -> bool:
    if value is None or value is pd.NA or value is pd.NaT:
        return True
    if isinstance(value, (float, np.floating)) and math.isnan(value):
        return True
    return False


def clean_text_value(value: str) -> str:
    """Supprime caractères invisibles, tabulations, espaces insécables, espaces multiples."""
    value = _INVISIBLE_RE.sub("", value)
    return _WS_RE.sub(" ", value).strip()


def normalize_key(text: str) -> str:
    """Clé de comparaison : sans accents, minuscules, sans ponctuation ni espaces."""
    decomposed = unicodedata.normalize("NFKD", str(text))
    no_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", "", no_accents.casefold())  # \W Unicode : garde l'arabe, etc.


def parse_number(value) -> float:
    """Convertit une valeur en float. Accepte « 1 250,50 », « 1.250,50 », « 1,250.50 »,
    « (1 000) » (négatif), « 12,5 € ». Lève ValueError sinon.

    Cas ambigu documenté : une seule virgule ou un seul point = séparateur décimal
    (« 1,250 » → 1,25).
    """
    if is_missing(value):
        raise ValueError("valeur manquante")
    if isinstance(value, (bool, np.bool_)):
        raise ValueError("booléen")
    if isinstance(value, (int, float, np.integer, np.floating)):
        return float(value)
    if not isinstance(value, str):
        raise ValueError("type non numérique")

    s = _INVISIBLE_RE.sub("", value)
    s = _CURRENCY_RE.sub("", s)
    s = re.sub(r"\s+", "", s)
    if not s:
        raise ValueError("vide")

    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative, s = True, s[1:-1]

    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):          # 1.250,50
            s = s.replace(".", "").replace(",", ".")
        else:                                     # 1,250.50
            s = s.replace(",", "")
    elif "," in s:
        if s.count(",") > 1:
            if not _THOUSANDS_COMMA_RE.match(s):
                raise ValueError("format numérique invalide")
            s = s.replace(",", "")
        else:
            s = s.replace(",", ".")
    elif s.count(".") > 1:
        if not _THOUSANDS_DOT_RE.match(s):
            raise ValueError("format numérique invalide")
        s = s.replace(".", "")

    if not _PLAIN_NUM_RE.match(s):
        raise ValueError("format numérique invalide")
    number = float(s)
    return -number if negative else number


def parse_date(value) -> pd.Timestamp:
    """Convertit une date (objet date/datetime ou texte JJ/MM/AAAA, AAAA-MM-JJ...)."""
    if is_missing(value):
        raise ValueError("valeur manquante")
    if isinstance(value, pd.Timestamp):
        return value
    if isinstance(value, np.datetime64):
        return pd.Timestamp(value)
    if isinstance(value, (datetime, date)):
        return pd.Timestamp(value)
    if not isinstance(value, str):
        raise ValueError("type non date")
    text = value.strip()
    if not _DATE_SHAPE_RE.match(text):
        raise ValueError("format de date invalide")
    for fmt in _DATE_FORMATS:
        try:
            return pd.Timestamp(datetime.strptime(text, fmt))
        except ValueError:
            continue
    raise ValueError("format de date invalide")
