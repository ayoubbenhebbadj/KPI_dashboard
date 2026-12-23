import pandas as pd
import pytest

from app.schemas.specs import FilterSpec, KpiFormat, KpiSpec
from app.services.kpi_service import compute_kpi, compute_kpis, group_aggregate


def K(agg, col=None, **kw):
    return KpiSpec(title="t", aggregation=agg, column=col, **kw)


def val(df, agg, col=None):
    return compute_kpi(df, K(agg, col)).value


def test_basic_aggregations_ignore_missing(df):
    assert val(df, "sum", "Quantité") == 115.0
    assert val(df, "mean", "Quantité") == pytest.approx(23.0)       # 115 / 5, pas / 6
    assert val(df, "median", "Quantité") == 20.0
    assert val(df, "min", "Quantité") == 5.0
    assert val(df, "max", "Quantité") == 50.0
    assert val(df, "count") == 6
    assert val(df, "count_values", "Quantité") == 5
    assert val(df, "missing", "Quantité") == 1
    assert val(df, "missing_rate", "Quantité") == pytest.approx(100 / 6)
    assert val(df, "distinct", "Région") == 3                        # manquant non compté


def test_text_and_identifier_columns_cannot_be_summed(df):
    for col in ("Région", "ID"):
        r = compute_kpi(df, K("sum", col))
        assert r.error and "n'est pas applicable" in r.error and r.value is None
    assert compute_kpi(df, K("distinct", "ID")).value == 6          # distinct autorisé


def test_empty_selection_conventions(df):
    empty = df.iloc[0:0]
    assert val(empty, "sum", "Quantité") == 0.0
    assert val(empty, "count") == 0
    assert val(empty, "mean", "Quantité") is None
    r = compute_kpi(empty, K("mean", "Quantité"))
    assert r.display == "—" and any("filtres" in m for m in r.messages)


def test_all_missing_column(df):
    d = df.assign(Quantité=float("nan"))
    assert val(d, "sum", "Quantité") == 0.0
    assert val(d, "mean", "Quantité") is None
    assert val(d, "missing_rate", "Quantité") == 100.0


def test_date_min_max_and_display(df):
    r = compute_kpi(df, K("min", "Date"))
    assert r.value == "2026-01-05" and r.display == "05/01/2026"


def test_display_french_format(df):
    big = pd.DataFrame({"v": [1250.5, 1000.0]})
    assert compute_kpi(big, K("sum", "v")).display == "2 250,50"
    assert compute_kpi(big, K("sum", "v", format=KpiFormat(decimals=0, suffix="DA"))).display == "2 251 DA"
    assert compute_kpi(df, K("count")).display == "6"
    assert compute_kpi(df, K("missing_rate", "Quantité")).display == "16,7 %"


def test_unknown_column_is_reported_not_raised(df):
    r = compute_kpi(df, K("sum", "Absente"))
    assert r.error and "introuvable" in r.error


def test_compute_kpis_filters_once_and_isolates_errors(df):
    specs = [K("sum", "Quantité"), K("sum", "Région"), K("count")]
    out = compute_kpis(df, specs, [FilterSpec(column="Région", kind="values", values=["Alger"])])
    assert out[0].value == 30.0 and out[2].value == 2 and out[0].n_rows == 2
    assert out[1].error                                              # n'empêche pas les autres


def test_formula_kpi(df):
    r = compute_kpi(df, KpiSpec(title="CA", aggregation="formula", formula="SOMME([Quantité]*[Prix])"))
    assert r.value == pytest.approx(10*2 + 20*4 + 30*0 + 50*1 + 5*3)  # ligne avec Quantité manquante ignorée
    bad = compute_kpi(df, KpiSpec(title="x", aggregation="formula", formula="SOMME([Région])"))
    assert bad.error


def test_spec_validation():
    with pytest.raises(ValueError):
        KpiSpec(title="x", aggregation="sum")                        # colonne requise
    with pytest.raises(ValueError):
        KpiSpec(title="x", aggregation="bidon", column="a")
    with pytest.raises(ValueError):
        KpiSpec(title="x", aggregation="formula")


# ---------------- groupes : la somme des groupes doit égaler le total
@pytest.mark.parametrize("agg,col", [("sum", "Quantité"), ("count", None), ("count_values", "Quantité"),
                                     ("missing", "Quantité")])
def test_additive_groups_reconcile_with_total(df, agg, col):
    res = group_aggregate(df, "Région", agg, col)
    assert sum(g["value"] for g in res["groups"]) == pytest.approx(res["total"])
    assert any(g["label"] == "(Non renseigné)" for g in res["groups"])  # ligne sans région conservée


@pytest.mark.parametrize("agg", ["mean", "median", "min", "max", "distinct", "missing_rate", "sum"])
def test_group_value_equals_direct_computation(df, agg):
    res = group_aggregate(df, "Région", agg, "Quantité")
    for g in res["groups"]:
        sub = df[df["Région"].isna()] if g["key"] is None else df[df["Région"] == g["key"]]
        direct = compute_kpi(sub, K(agg, "Quantité")).value
        assert g["value"] == (pytest.approx(direct) if direct is not None else None)


def test_group_sorting_and_top_n(df):
    res = group_aggregate(df, "Produit", "sum", "Quantité", top_n=2)
    assert [g["key"] for g in res["groups"]] == ["A", "B"] and res["truncated"] and res["n_groups_total"] == 3
    asc = group_aggregate(df, "Produit", "sum", "Quantité", sort="value_asc")
    assert asc["groups"][0]["key"] == "C" or asc["groups"][0]["value"] <= asc["groups"][-1]["value"]


def test_group_by_month_is_chronological(df):
    res = group_aggregate(df, "Date", "sum", "Quantité", granularity="mois")
    assert [g["key"] for g in res["groups"][:3]] == ["2026-01", "2026-02", "2026-04"]
    assert res["groups"][0]["label"] == "01/2026" and res["groups"][0]["value"] == 30.0
    assert res["groups"][-1]["label"] == "(Non renseigné)"
    q = group_aggregate(df, "Date", "count", granularity="trimestre")
    assert [g["label"] for g in q["groups"][:2]] == ["T1 2026", "T2 2026"]


def test_filtered_groups_match_filtered_kpi(df):
    from app.services.filter_service import apply_filters
    f = [FilterSpec(column="Produit", kind="values", values=["A", "B"])]
    sub = apply_filters(df, f)
    res = group_aggregate(sub, "Région", "sum", "Quantité")
    assert res["total"] == compute_kpis(df, [K("sum", "Quantité")], f)[0].value
    assert sum(g["value"] for g in res["groups"]) == pytest.approx(res["total"])
