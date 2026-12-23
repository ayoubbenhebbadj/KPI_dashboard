import pytest

from app.core.errors import FormulaError
from app.services.formula_service import evaluate_formula, validate_formula


def ev(text, df):
    return evaluate_formula(text, df).value


def test_precedence_parentheses_unary(df):
    assert ev("2 + 3 * 4", df) == 14
    assert ev("(2 + 3) * 4", df) == 20
    assert ev("-2 * -3", df) == 6
    assert ev("10 - 4 - 3", df) == 3                         # associativité à gauche
    assert ev("100 / 4 / 5", df) == 5


def test_aggregate_functions_and_case_accent_insensitive(df):
    assert ev("SOMME([Quantité])", df) == 115
    assert ev("somme([quantite])", df) == 115                 # casse + accents tolérés
    assert ev("MÉDIANE([Quantité])", df) == 20
    assert ev("MOYENNE([Quantité])", df) == pytest.approx(23)
    assert ev("NB()", df) == 6
    assert ev("NBDISTINCT([Produit])", df) == 3
    assert ev("NBVIDES([Quantité])", df) == 1
    assert ev("NBVALEURS([Région])", df) == 5


def test_ratio_and_rowwise(df):
    assert ev("SOMME([Quantité]) / NBDISTINCT([Produit])", df) == pytest.approx(115 / 3)
    assert ev("(SOMME([Quantité]) - 15) / SOMME([Quantité]) * 100", df) == pytest.approx(100 * 100 / 115)
    assert ev("MAX([Quantité] * [Prix])", df) == 80


def test_division_by_zero_does_not_crash(df):
    r = evaluate_formula("SOMME([Quantité]) / 0", df)
    assert r.value is None and "zéro" in r.warnings[0]
    r = evaluate_formula("SOMME([Quantité] / [Prix])", df)      # une ligne avec Prix = 0
    assert r.value == pytest.approx(10/2 + 20/4 + 50/1 + 5/3) and "1 ligne" in r.warnings[0]


def test_empty_selection_gives_none_not_error(df):
    assert ev("MOYENNE([Quantité]) * 2", df.iloc[0:0]) is None
    assert ev("SOMME([Quantité])", df.iloc[0:0]) == 0


@pytest.mark.parametrize("bad,msg", [
    ("", "vide"),
    ("SOMME([Région])", "numérique"),
    ("SOMME([ID])", "numérique"),
    ("SOMME([Absente])", "introuvable"),
    ("SOMME(", "attendu|inattendu"),
    ("SOMME([Quantité]))", "inattendu"),
    ("2 +", "inattendue"),
    ("FOO([Quantité])", "Fonction inconnue"),
    ("SOMME([Quantité], [Prix])", "un seul argument"),
    ("SOMME(3)", "attend une colonne"),
    ("[Quantité]", "numérique|valeur unique"),
    ("NBDISTINCT([Quantité] + 1)", "attend une colonne"),
    ("NB(1)", "pas d'argument"),
    ("1,5 + 2", "inattendu"),
])
def test_invalid_formulas(df, bad, msg):
    with pytest.raises(FormulaError, match=msg):
        evaluate_formula(bad, df)


@pytest.mark.parametrize("attack", [
    "__import__('os').system('echo pwn')",
    "SOMME([Quantité]).__class__",
    "open('/etc/passwd')",
    "SOMME([Quantité]) ; 1",
    "exec('1')",
    "lambda: 1",
    "[Quantité] if 1 else 2",
])
def test_code_injection_is_impossible(df, attack):
    with pytest.raises(FormulaError):
        evaluate_formula(attack, df)


def test_limits(df):
    with pytest.raises(FormulaError, match="trop longue"):
        evaluate_formula("1+" * 300 + "1", df)
    with pytest.raises(FormulaError):
        evaluate_formula("(" * 100 + "1" + ")" * 100, df)


def test_validate_returns_columns_without_real_data(df):
    assert validate_formula("SOMME([Quantité]*[Prix]) / NB()", df) == ["Quantité", "Prix"]
    with pytest.raises(FormulaError):
        validate_formula("SOMME([Région])", df)
