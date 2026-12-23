import pandas as pd
import pytest
from openpyxl import Workbook

from app.services.analysis_service import prepare_dataset
from app.services.cleaning_service import clean_dataframe
from app.services.excel_service import ExcelReadError, load_sheet


def _make_xlsx(path, rows, sheet="Données"):
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    for r in rows:
        ws.append(r)
    wb.save(path)
    return path


def test_header_detection_skips_junk_rows_and_names_blank_columns(tmp_path):
    path = _make_xlsx(tmp_path / "a.xlsx", [
        ["Afficher/Masquer les colonnes"],
        ["Produit", "Qté", None, "Qté"],
        ["A", 1, "x", 2],
        [None, None, None, None],
        ["B", 3, "y", 4],
    ])
    loaded = load_sheet(path)
    assert loaded.header_row == 1
    assert list(loaded.df.columns) == ["Produit", "Qté", "Colonne_3", "Qté (2)"]
    assert len(loaded.df) == 2                      # la ligne vide est ignorée
    codes = {n.code for n in loaded.notes}
    assert {"header_detected", "unnamed_columns", "duplicate_column_names", "empty_rows_ignored"} <= codes


def test_unsupported_and_missing_sheet(tmp_path):
    bad = tmp_path / "a.csv"
    bad.write_text("a,b")
    with pytest.raises(ExcelReadError):
        load_sheet(bad)
    ok = _make_xlsx(tmp_path / "b.xlsx", [["a"], [1]])
    with pytest.raises(ExcelReadError):
        load_sheet(ok, sheet="Inconnue")


def test_cleaning_trims_but_never_drops_rows_or_changes_case():
    df = pd.DataFrame({"Dépôt": ["Setif\t\t", "  Dépôt  Miral ", "   ", None, "Setif\t\t"]})
    res = clean_dataframe(df)
    assert res.df["Dépôt"].tolist() == ["Setif", "Dépôt Miral", None, None, "Setif"]
    assert len(res.df) == len(df)                   # aucune ligne supprimée
    assert df["Dépôt"].iloc[0] == "Setif\t\t"       # entrée non modifiée
    assert any(o.code == "whitespace_trimmed" for o in res.operations)


def test_full_pipeline_types_and_warnings(tmp_path):
    rows = [["Réf", "Région", "ID - Site", "Quantité", "Date", "Prix"]]
    for i in range(1, 31):
        rows.append([f"R{i}", "Alger" if i % 2 else "alger ", 5, "1 250,50" if i != 7 else "abc",
                     "20/12/2026" if i != 8 else "05/01/2026", "12,5"])
    rows.append(["R1", "Alger", 5, "1 250,50", "20/12/2026", "12,5"])   # R1 existe déjà : 2 copies supplémentaires
    rows.append(["R1", "Alger", 5, "1 250,50", "20/12/2026", "12,5"])
    path = _make_xlsx(tmp_path / "c.xlsx", rows)

    ds = prepare_dataset(path)
    kinds = {p.name: p.kind for p in ds.profiles}
    assert kinds["Quantité"] == "numeric"
    assert kinds["Prix"] == "numeric"
    assert kinds["Date"] == "date"
    assert kinds["ID - Site"] == "identifier"        # jamais additionné
    assert kinds["Région"] == "categorical"
    assert kinds["Réf"] == "identifier"

    qty = next(p for p in ds.profiles if p.name == "Quantité")
    assert qty.invalid_count == 1 and qty.invalid_examples == ["abc"]
    assert qty.stats["sum"] == pytest.approx(1250.5 * 31)  # 'abc' ignoré, rien d'autre perdu

    assert len(ds.df) == 32                            # aucune ligne supprimée
    assert ds.meta["duplicate_rows"] == 2          # 3 lignes identiques = 2 doublons
    codes = {w.code for w in ds.warnings}
    assert {"invalid_values", "duplicate_rows"} <= codes
    assert all(isinstance(w.message, str) for w in ds.warnings)
    assert ds.df["Date"].dt.day.max() == 20


def test_inconsistent_categories_detected(tmp_path):
    rows = [["Famille", "Valeur"]] + [["Pakaging", 1], ["pakaging", 2], ["Autre", 3]] * 5
    ds = prepare_dataset(_make_xlsx(tmp_path / "d.xlsx", rows))
    w = [w for w in ds.warnings if w.code == "inconsistent_categories"]
    assert w and w[0].column == "Famille" and w[0].count == 1
    assert ds.df["Famille"].nunique() == 3             # aucune fusion automatique


def test_native_excel_dates(tmp_path):
    from datetime import datetime
    rows = [["Date", "V"]] + [[datetime(2026, 12, d), d] for d in range(1, 6)]
    ds = prepare_dataset(_make_xlsx(tmp_path / "e.xlsx", rows))
    assert {p.name: p.kind for p in ds.profiles}["Date"] == "date"
    assert ds.profiles[0].date_range == {"min": "2026-12-01", "max": "2026-12-05"}
