import os
import tempfile

# Les tests API utilisent un dossier de données TEMPORAIRE (jamais les vraies données).
os.environ.setdefault("KPI_DATA_DIR", tempfile.mkdtemp(prefix="kpi_tests_"))

import pandas as pd
import pytest


@pytest.fixture
def df():
    """Petit jeu de données couvrant texte, numérique avec manquants, dates avec heures."""
    return pd.DataFrame({
        "Région": ["Alger", "Alger", "Oran", "Oran", "Blida", None],
        "Produit": ["A", "B", "A", "C", "A", "B"],
        "Quantité": [10.0, 20.0, 30.0, None, 50.0, 5.0],
        "Prix": [2.0, 4.0, 0.0, 8.0, 1.0, 3.0],
        "Date": pd.to_datetime(["2026-01-05", "2026-01-31 18:30", "2026-02-10",
                                "2026-02-28", "2026-04-01", None], format="ISO8601"),
        "ID": ["1", "2", "3", "4", "5", "6"],
    })


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.database.db import Base, engine
    from app.main import app
    from app.services import dataset_cache
    import shutil

    from app.core.config import UPLOAD_DIR
    shutil.rmtree(UPLOAD_DIR, ignore_errors=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    Base.metadata.drop_all(engine)
    dataset_cache._cache.clear()
    with TestClient(app) as c:      # démarre le lifespan => create_all
        yield c
