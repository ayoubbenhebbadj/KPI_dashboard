"""Configuration centrale de l'application (chemins, limites, seuils de détection)."""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]  # .../backend
DATA_DIR = Path(os.getenv("KPI_DATA_DIR", BASE_DIR / "data"))
UPLOAD_DIR = DATA_DIR / "uploads"
DB_DIR = DATA_DIR / "db"
DATABASE_URL = os.getenv("KPI_DATABASE_URL", f"sqlite:///{DB_DIR / 'app.db'}")

ALLOWED_ORIGINS = os.getenv("KPI_ALLOWED_ORIGINS", "http://localhost:5173").split(",")

SUPPORTED_EXTENSIONS = {".xlsx", ".xlsm", ".xls"}
MAX_UPLOAD_MB = int(os.getenv("KPI_MAX_UPLOAD_MB", "50"))

# --- Seuils de détection de types (analyse de colonnes) ---
TYPE_MATCH_THRESHOLD = 0.90      # part minimale de valeurs convertibles pour typer une colonne
MAX_CATEGORIES = 100             # au-delà : colonne considérée comme "texte" libre
LOW_CARDINALITY_MAX = 30         # colonnes proposables en filtre à choix multiple
HEADER_SCAN_ROWS = 20            # lignes examinées pour détecter l'en-tête
PREVIEW_ROWS = 50


def ensure_dirs() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    DB_DIR.mkdir(parents=True, exist_ok=True)
