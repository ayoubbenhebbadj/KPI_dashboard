import io
from datetime import datetime
from pathlib import Path

import pytest
from openpyxl import Workbook

from app.core.config import UPLOAD_DIR


def make_xlsx(rows, sheet="Ventes", junk_row=False) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    if junk_row:
        ws.append(["Export du 20/12/2026"])
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def sales_rows(extra_col=True):
    head = ["Région", "Produit", "Quantité", "Prix", "Date"]
    data = [
        ["Alger", "A", "10", "2,5", "05/01/2026"],
        ["Alger", "B", "1 250,50", "4", "15/01/2026"],
        ["Oran", "A", "30", "1,5", "10/02/2026"],
        ["Oran", "C", "", "8", "20/02/2026"],
        ["Blida", "A", "50", "1", "01/04/2026"],
        [None, "B", "5", "3", "02/04/2026"],
    ]
    return [head] + data


def upload(client, content: bytes, name="ventes.xlsx"):
    return client.post("/api/fichiers", files={"file": (name, content,
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})


def create(client, rows=None, name="Mon tableau", **kw):
    up = upload(client, make_xlsx(rows or sales_rows(), junk_row=True)).json()
    r = client.post("/api/dashboards", json={"staging_id": up["staging_id"], "name": name, **kw})
    assert r.status_code == 201, r.text
    return r.json()


# ------------------------------------------------------------------ upload
def test_upload_returns_analysis_and_preview_in_french(client):
    r = upload(client, make_xlsx(sales_rows(), junk_row=True))
    assert r.status_code == 200
    j = r.json()
    assert j["report"]["meta"]["header_row"] == 1 and j["report"]["meta"]["n_rows"] == 6
    kinds = {c["name"]: c["kind"] for c in j["report"]["columns"]}
    assert kinds["Quantité"] == "numeric" and kinds["Date"] == "date" and kinds["Région"] == "categorical"
    assert len(j["preview"]["rows"]) == 6
    assert any("manquante" in w["message"] for w in j["report"]["warnings"])


def test_upload_rejects_bad_files_with_french_message(client):
    r = client.post("/api/fichiers", files={"file": ("x.csv", b"a,b\n1,2", "text/csv")})
    assert r.status_code == 422 and "non supporté" in r.json()["detail"]
    r = client.post("/api/fichiers", files={"file": ("x.xlsx", b"pas un excel", "application/octet-stream")})
    assert r.status_code == 422 and "Impossible de lire" in r.json()["detail"]
    r = client.post("/api/fichiers", files={"file": ("x.xlsx", b"", "application/octet-stream")})
    assert r.status_code == 422 and "vide" in r.json()["detail"]


def test_reanalyse_other_sheet(client):
    wb = Workbook()
    wb.active.title = "Un"
    wb.active.append(["a"]); wb.active.append([1])
    ws = wb.create_sheet("Deux"); ws.append(["b", "c"]); ws.append([1, 2]); ws.append([3, 4])
    buf = io.BytesIO(); wb.save(buf)
    up = upload(client, buf.getvalue()).json()
    assert up["report"]["meta"]["sheets"] == ["Un", "Deux"]
    j = client.post(f"/api/fichiers/{up['staging_id']}/analyser", json={"sheet": "Deux"}).json()
    assert j["report"]["meta"]["n_columns"] == 2 and j["report"]["meta"]["n_rows"] == 2


def test_staging_id_path_traversal_rejected(client):
    r = client.post("/api/fichiers/..%2F..%2Fetc/analyser", json={})
    assert r.status_code in (404, 422)
    r = client.post("/api/dashboards", json={"staging_id": "../../etc/passwd"})
    assert r.status_code == 422


# ------------------------------------------------------------- dashboards CRUD
def test_create_list_rename_config_delete(client):
    d = create(client)
    assert d["name"] == "Mon tableau" and d["config"]["kpis"] and d["config"]["charts"] and d["config"]["layout"]
    assert d["versions"][0]["is_current"] and d["file_name"] == "ventes.xlsx"
    assert [x["id"] for x in client.get("/api/dashboards").json()] == [d["id"]]

    assert client.patch(f"/api/dashboards/{d['id']}", json={"name": "Renommé"}).json()["name"] == "Renommé"
    assert client.patch(f"/api/dashboards/{d['id']}", json={"name": ""}).status_code == 422

    cfg = d["config"]
    cfg["kpis"] = cfg["kpis"][:1]
    cfg["kpis"][0]["title"] = "Mon KPI"
    saved = client.put(f"/api/dashboards/{d['id']}/config", json=cfg).json()
    assert client.get(f"/api/dashboards/{d['id']}").json()["config"]["kpis"][0]["title"] == "Mon KPI"
    assert saved["config"]["kpis"][0]["title"] == "Mon KPI"

    folder = UPLOAD_DIR / str(d["id"])
    assert folder.exists()
    assert client.delete(f"/api/dashboards/{d['id']}").status_code == 204
    assert not folder.exists() and client.get(f"/api/dashboards/{d['id']}").status_code == 404


def test_each_file_is_an_independent_dashboard(client):
    a = create(client, name="A")
    b = create(client, rows=[["X", "Y"], [1, 2], [3, 4]], name="B")
    assert a["id"] != b["id"]
    cols_a = {c["name"] for c in client.get(f"/api/dashboards/{a['id']}/analyse").json()["columns"]}
    cols_b = {c["name"] for c in client.get(f"/api/dashboards/{b['id']}/analyse").json()["columns"]}
    assert "Région" in cols_a and cols_b == {"X", "Y"}


def test_invalid_config_rejected(client):
    d = create(client)
    cfg = d["config"]
    cfg["kpis"].append({"title": "x", "aggregation": "sum"})       # colonne manquante
    r = client.put(f"/api/dashboards/{d['id']}/config", json=cfg)
    assert r.status_code == 422 and r.json()["detail"] == "Requête invalide."


# ----------------------------------------------------------- calculs + filtres
def _kpi(title, agg, col=None):
    return {"title": title, "aggregation": agg, "column": col}


def test_compute_matches_manual_values_and_filters_apply_everywhere(client):
    d = create(client)
    url = f"/api/dashboards/{d['id']}/calculer"
    body = {"kpis": [_kpi("Q", "sum", "Quantité"), _kpi("N", "count"), _kpi("Moy", "mean", "Quantité")],
            "charts": [{"type": "bar", "title": "par région", "x": "Région", "y": "Quantité", "aggregation": "sum"},
                       {"type": "donut", "title": "d", "x": "Région", "y": "Quantité", "aggregation": "sum"}]}
    full = client.post(url, json=body).json()
    q = {k["title"]: k for k in full["kpis"]}
    assert q["Q"]["value"] == pytest.approx(10 + 1250.5 + 30 + 50 + 5)      # "1 250,50" lu correctement
    assert q["Moy"]["value"] == pytest.approx(1345.5 / 5)                  # case vide ignorée
    assert q["Q"]["display"] == "1 345,50" and q["N"]["display"] == "6"

    body["filters"] = [{"column": "Région", "kind": "values", "values": ["Alger", "Oran"]}]
    flt = client.post(url, json=body).json()
    fq = {k["title"]: k for k in flt["kpis"]}
    assert flt["n_rows_total"] == 6 and flt["n_rows_filtered"] == 4
    assert fq["Q"]["value"] == pytest.approx(10 + 1250.5 + 30) and fq["N"]["value"] == 4
    for chart in flt["charts"]:                                             # même sous-ensemble partout
        assert sum(g["value"] for g in chart["groups"]) == pytest.approx(fq["Q"]["value"])
        assert {g["key"] for g in chart["groups"]} == {"Alger", "Oran"}


def test_date_filter_and_month_chart(client):
    d = create(client)
    body = {"filters": [{"column": "Date", "kind": "date_range", "start": "2026-01-01", "end": "2026-02-28"}],
            "kpis": [_kpi("N", "count")],
            "charts": [{"type": "line", "title": "t", "x": "Date", "y": "Quantité", "aggregation": "sum",
                        "granularity": "mois"}]}
    j = client.post(f"/api/dashboards/{d['id']}/calculer", json=body).json()
    assert j["kpis"][0]["value"] == 4
    assert [g["label"] for g in j["charts"][0]["groups"]] == ["01/2026", "02/2026"]


def test_default_config_computes_without_errors(client):
    d = create(client)
    j = client.post(f"/api/dashboards/{d['id']}/calculer", json={}).json()
    assert j["kpis"] and j["charts"]
    assert all(k["error"] is None for k in j["kpis"]), [k for k in j["kpis"] if k["error"]]
    assert all(c["error"] is None for c in j["charts"]), [c for c in j["charts"] if c["error"]]
    assert {c["type"] for c in j["charts"]} >= {"bar", "table"}


def test_errors_are_isolated_per_visual_and_in_french(client):
    d = create(client)
    body = {"kpis": [_kpi("ok", "count"), _kpi("mauvais", "sum", "Région"), _kpi("absent", "sum", "Zzz")],
            "charts": [{"type": "pie", "title": "p", "x": "Région", "y": "Quantité", "aggregation": "mean"},
                       {"type": "histogram", "title": "h", "x": "Région"},
                       {"type": "bar", "title": "ok", "x": "Région", "aggregation": "count"}]}
    j = client.post(f"/api/dashboards/{d['id']}/calculer", json=body).json()
    assert j["kpis"][0]["error"] is None and "n'est pas applicable" in j["kpis"][1]["error"]
    assert "introuvable" in j["kpis"][2]["error"]
    assert "secteurs" in j["charts"][0]["error"] and "numérique" in j["charts"][1]["error"]
    assert j["charts"][2]["error"] is None


def test_invalid_filter_fails_the_request(client):
    d = create(client)
    r = client.post(f"/api/dashboards/{d['id']}/calculer",
                    json={"filters": [{"column": "Région", "kind": "range", "min": 1}]})
    assert r.status_code == 422 and "plage numérique" in r.json()["detail"]


def test_pie_other_slice_keeps_total_exact(client):
    d = create(client)
    body = {"charts": [{"type": "pie", "title": "p", "x": "Produit", "y": "Quantité", "aggregation": "sum",
                        "top_n": 1}]}
    c = client.post(f"/api/dashboards/{d['id']}/charts/calculer", json=body).json()["charts"][0]
    assert [g["label"] for g in c["groups"]][-1] == "Autres"
    assert sum(g["value"] for g in c["groups"]) == pytest.approx(c["total"])


def test_histogram_scatter_table(client):
    d = create(client)
    body = {"charts": [{"type": "histogram", "title": "h", "x": "Quantité", "bins": 4},
                       {"type": "scatter", "title": "s", "x": "Quantité", "y": "Prix"},
                       {"type": "table", "title": "t", "limit": 2, "offset": 1, "sort_by": "Quantité",
                        "descending": True}]}
    h, s, t = client.post(f"/api/dashboards/{d['id']}/charts/calculer", json=body).json()["charts"]
    assert sum(b["count"] for b in h["bins"]) == 5 and h["n_missing"] == 1
    assert s["n_points_total"] == 5 and not s["sampled"]
    assert t["total_rows"] == 6 and len(t["rows"]) == 2 and t["rows"][0]["Quantité"] == 50.0


def test_preview_pagination(client):
    d = create(client)
    j = client.get(f"/api/dashboards/{d['id']}/apercu?offset=2&limit=3").json()
    assert j["total_rows"] == 6 and len(j["rows"]) == 3 and j["rows"][0]["Région"] == "Oran"


def test_filter_domain_and_formula_validation(client):
    d = create(client)
    dom = client.get(f"/api/dashboards/{d['id']}/colonnes/domaine", params={"column": "Région"}).json()
    assert {v["value"]: v["count"] for v in dom["values"]} == {"Alger": 2, "Oran": 2, "Blida": 1}
    dom = client.get(f"/api/dashboards/{d['id']}/colonnes/domaine", params={"column": "Quantité"}).json()
    assert dom["min"] == 5.0 and dom["max"] == 1250.5
    ok = client.post(f"/api/dashboards/{d['id']}/formules/valider", json={"formula": "SOMME([Quantité]*[Prix])"})
    assert ok.json() == {"valide": True, "colonnes": ["Quantité", "Prix"]}
    bad = client.post(f"/api/dashboards/{d['id']}/formules/valider", json={"formula": "SOMME([Région])"})
    assert bad.status_code == 422 and "numérique" in bad.json()["detail"]
    f = {"title": "F", "aggregation": "formula", "formula": "SOMME([Quantité]) / NB()"}
    r = client.post(f"/api/dashboards/{d['id']}/kpis/calculer", json={"kpis": [f]}).json()
    assert r["kpis"][0]["value"] == pytest.approx(1345.5 / 6)


# ------------------------------------------------------------------- versions
def add_version(client, d, rows, **form):
    return client.post(f"/api/dashboards/{d['id']}/versions",
                       files={"file": ("ventes_v2.xlsx", make_xlsx(rows), "application/octet-stream")},
                       data={k: str(v) for k, v in form.items()})


def test_replace_mode_keeps_config_recomputes_and_keeps_previous(client):
    d = create(client)
    cfg_before = client.get(f"/api/dashboards/{d['id']}").json()["config"]
    rows2 = sales_rows() + [["Alger", "D", "100", "2", "03/05/2026"]]
    r = add_version(client, d, rows2, mode="replace", keep_previous=True)
    assert r.status_code == 201 and r.json()["config_issues"] == []
    after = client.get(f"/api/dashboards/{d['id']}").json()
    assert after["config"] == cfg_before                                   # configuration intacte
    assert len(after["versions"]) == 2 and after["current_version_id"] == r.json()["version"]["id"]
    j = client.post(f"/api/dashboards/{d['id']}/kpis/calculer", json={"kpis": [_kpi("N", "count")]}).json()
    assert j["kpis"][0]["value"] == 7
    old = client.post(f"/api/dashboards/{d['id']}/kpis/calculer",
                      json={"kpis": [_kpi("N", "count")], "version_id": d["current_version_id"]}).json()
    assert old["kpis"][0]["value"] == 6                                    # ancienne version toujours calculable


def test_replace_without_keep_deletes_old_file(client):
    d = create(client)
    old_path = Path(UPLOAD_DIR / str(d["id"]))
    before = {p.name for p in old_path.iterdir()}
    r = add_version(client, d, sales_rows(), mode="replace", keep_previous=False)
    assert r.status_code == 201
    after = client.get(f"/api/dashboards/{d['id']}").json()
    assert len(after["versions"]) == 1
    names = {p.name for p in old_path.iterdir()}
    assert len(names) == 1 and not (names & before)


def test_history_mode_switch_and_delete(client):
    d = create(client)
    v1 = d["current_version_id"]
    v2 = add_version(client, d, sales_rows() + [["Alger", "Z", "1", "1", "01/06/2026"]], mode="history").json()["version"]["id"]
    assert client.get(f"/api/dashboards/{d['id']}").json()["update_mode"] == "history"
    assert client.put(f"/api/dashboards/{d['id']}/versions/courante", json={"version_id": v1}).status_code == 200
    n = client.post(f"/api/dashboards/{d['id']}/kpis/calculer", json={"kpis": [_kpi("N", "count")]}).json()
    assert n["kpis"][0]["value"] == 6
    assert client.delete(f"/api/dashboards/{d['id']}/versions/{v1}").status_code == 204   # supprime la courante
    assert client.get(f"/api/dashboards/{d['id']}").json()["current_version_id"] == v2
    r = client.delete(f"/api/dashboards/{d['id']}/versions/{v2}")
    assert r.status_code == 422 and "seule version" in r.json()["detail"]


def test_new_version_with_missing_columns_reports_issues_without_losing_config(client):
    d = create(client)
    new_rows = [["Région", "Produit", "Quantité"], ["Alger", "A", "5"], ["Oran", "B", "7"]]   # plus de Prix/Date
    r = add_version(client, d, new_rows, mode="replace").json()
    assert r["config_issues"], "les visuels dépendant de Prix/Date doivent être signalés"
    assert all("absentes de cette version" in i["message"] for i in r["config_issues"])
    cfg = client.get(f"/api/dashboards/{d['id']}").json()["config"]
    assert len(cfg["kpis"]) == len(d["config"]["kpis"])                      # rien n'est supprimé
    j = client.post(f"/api/dashboards/{d['id']}/calculer", json={}).json()   # les autres visuels fonctionnent
    assert any(k["error"] is None for k in j["kpis"]) and j["config_issues"]


def test_persistence_across_restart(client):
    d = create(client, name="Persistant")
    from fastapi.testclient import TestClient

    from app.main import app
    with TestClient(app) as fresh:          # « redémarrage » : nouvelle app, même base et mêmes fichiers
        got = fresh.get(f"/api/dashboards/{d['id']}").json()
        assert got["name"] == "Persistant" and got["config"] == d["config"]
        j = fresh.post(f"/api/dashboards/{d['id']}/calculer", json={}).json()
        assert j["kpis"][0]["value"] == 6


def test_validation_errors_in_french(client):
    r = client.post("/api/dashboards", json={})
    assert r.status_code == 422 and r.json()["detail"] == "Requête invalide."
    assert client.get("/api/dashboards/999").json()["detail"] == "Tableau de bord introuvable."


def test_meta_and_allowed_aggregations_are_served_by_backend(client):
    m = client.get("/api/meta").json()
    assert m["aggregations"]["sum"] == "Somme" and m["chart_types"]["donut"] == "Anneau"
    d = create(client)
    cols = {c["name"]: c for c in client.get(f"/api/dashboards/{d['id']}/analyse").json()["columns"]}
    assert "sum" in cols["Quantité"]["allowed_aggregations"]
    assert "sum" not in cols["Région"]["allowed_aggregations"] and "distinct" in cols["Région"]["allowed_aggregations"]
    assert "min" in cols["Date"]["allowed_aggregations"] and "mean" not in cols["Date"]["allowed_aggregations"]


def test_column_names_with_special_characters_work_everywhere(client):
    rows = [["Dépôt/Van", "Prix/Unité (DA)", "Qté #1?"], ["A/B", "1,5", 2], ["C", "2,5", 4], ["A/B", "3", 6]]
    d = create(client, rows=rows)
    dom = client.get(f"/api/dashboards/{d['id']}/colonnes/domaine", params={"column": "Dépôt/Van"})
    assert dom.status_code == 200 and {v["value"] for v in dom.json()["values"]} == {"A/B", "C"}
    body = {"filters": [{"column": "Dépôt/Van", "kind": "values", "values": ["A/B"]}],
            "kpis": [{"title": "s", "aggregation": "sum", "column": "Qté #1?"}]}
    assert client.post(f"/api/dashboards/{d['id']}/calculer", json=body).json()["kpis"][0]["value"] == 8
