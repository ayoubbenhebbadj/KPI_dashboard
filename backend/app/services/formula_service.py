"""Formules KPI personnalisées — analyseur maison, SANS eval() ni exec().

Syntaxe (noms de colonnes entre crochets) :
    SOMME([Quantité]) / NBDISTINCT([Produit])
    SOMME([Prix] * [Quantité])                   (calcul ligne par ligne, puis somme)
    (SOMME([A]) - SOMME([B])) / SOMME([A]) * 100

Fonctions : SOMME, MOYENNE, MEDIANE, MIN, MAX, NB(), NBVALEURS, NBDISTINCT, NBVIDES.
Opérateurs : + - * / ( ) et le moins unaire. Nombres décimaux avec un point (1.5).
Seuls des appels de fonctions de cette liste blanche sont possibles.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from app.core.errors import FormulaError
from app.services.aggregation import aggregate_series
from app.services.filter_service import column_kind
from app.utils.parsing import normalize_key

MAX_LENGTH = 500
MAX_DEPTH = 40

_TOKEN_RE = re.compile(
    r"(?P<num>\d+(?:\.\d+)?)|(?P<col>\[[^\[\]]+\])|(?P<id>[^\W\d]\w*)|(?P<op>[-+*/(),])"
)

_AGG_FUNCS = {"somme": "sum", "moyenne": "mean", "mediane": "median", "min": "min", "max": "max"}
_COLUMN_FUNCS = {"nbvaleurs": "count_values", "nbdistinct": "distinct", "nbvides": "missing"}


@dataclass
class FormulaResult:
    value: float | None
    warnings: list[str] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)


# --------------------------------------------------------------- lexer / parser

def _tokenize(text: str) -> list[tuple[str, str, int]]:
    tokens, pos = [], 0
    while pos < len(text):
        if text[pos].isspace():
            pos += 1
            continue
        m = _TOKEN_RE.match(text, pos)
        if not m:
            raise FormulaError(f"Caractère inattendu « {text[pos]} » à la position {pos + 1}.")
        kind = m.lastgroup
        tokens.append((kind, m.group(), pos))
        pos = m.end()
    return tokens


class _Parser:
    def __init__(self, tokens):
        self.t, self.i, self.depth = tokens, 0, 0

    def _peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None, None)

    def _take(self):
        tok = self._peek()
        self.i += 1
        return tok

    def _expect(self, value):
        kind, val, pos = self._take()
        if val != value:
            raise FormulaError(f"« {value} » attendu" + (f" à la position {pos + 1}." if pos is not None else " à la fin de la formule."))

    def parse(self):
        if not self.t:
            raise FormulaError("La formule est vide.")
        node = self.expr()
        if self.i < len(self.t):
            _, val, pos = self._peek()
            raise FormulaError(f"Élément inattendu « {val} » à la position {pos + 1}.")
        return node

    def expr(self):
        node = self.term()
        while self._peek()[1] in ("+", "-"):
            op = self._take()[1]
            node = ("bin", op, node, self.term())
        return node

    def term(self):
        node = self.factor()
        while self._peek()[1] in ("*", "/"):
            op = self._take()[1]
            node = ("bin", op, node, self.factor())
        return node

    def factor(self):
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise FormulaError("Formule trop complexe (imbrication excessive).")
        try:
            kind, val, pos = self._take()
            if kind is None:
                raise FormulaError("La formule se termine de façon inattendue.")
            if val == "-":
                return ("neg", self.factor())
            if kind == "num":
                return ("num", float(val))
            if kind == "col":
                return ("col", val[1:-1].strip())
            if val == "(":
                node = self.expr()
                self._expect(")")
                return node
            if kind == "id":
                name = normalize_key(val)
                if name not in _AGG_FUNCS and name not in _COLUMN_FUNCS and name != "nb":
                    raise FormulaError(
                        f"Fonction inconnue : « {val} ». Fonctions disponibles : SOMME, MOYENNE, MEDIANE, "
                        "MIN, MAX, NB, NBVALEURS, NBDISTINCT, NBVIDES.")
                self._expect("(")
                args = []
                if self._peek()[1] != ")":
                    args.append(self.expr())
                    if self._peek()[1] == ",":
                        raise FormulaError(f"La fonction {val.upper()} n'accepte qu'un seul argument.")
                self._expect(")")
                return ("call", name, args)
            raise FormulaError(f"Élément inattendu « {val} » à la position {pos + 1}.")
        finally:
            self.depth -= 1


def parse_formula(text: str):
    if text is None or len(text) > MAX_LENGTH:
        raise FormulaError(f"La formule est trop longue (maximum {MAX_LENGTH} caractères).")
    try:
        return _Parser(_tokenize(text)).parse()
    except RecursionError as exc:
        raise FormulaError("Formule trop complexe.") from exc


def referenced_columns(node) -> list[str]:
    found: list[str] = []

    def walk(n):
        if n[0] == "col":
            found.append(n[1])
        elif n[0] == "neg":
            walk(n[1])
        elif n[0] == "bin":
            walk(n[2]); walk(n[3])
        elif n[0] == "call":
            for a in n[2]:
                walk(a)

    walk(node)
    return list(dict.fromkeys(found))


# ------------------------------------------------------------------ evaluation

def _resolve(df: pd.DataFrame, name: str) -> str:
    if name in df.columns:
        return name
    key = normalize_key(name)
    matches = [c for c in df.columns if normalize_key(c) == key]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise FormulaError(f"Nom de colonne ambigu : « {name} ».")
    raise FormulaError(f"Colonne introuvable : « {name} ».")


class _Ctx:
    def __init__(self, df):
        self.df, self.row_div_zero, self.scalar_div_zero = df, 0, False


def _numeric_column(ctx: _Ctx, name: str) -> pd.Series:
    col = _resolve(ctx.df, name)
    s = ctx.df[col]
    if column_kind(s) != "numeric":
        raise FormulaError(f"La colonne « {col} » n'est pas numérique : elle ne peut pas servir à un calcul.")
    return s


def _eval(node, ctx: _Ctx):
    tag = node[0]
    if tag == "num":
        return node[1]
    if tag == "col":
        return _numeric_column(ctx, node[1])
    if tag == "neg":
        v = _eval(node[1], ctx)
        return None if v is None else -v
    if tag == "bin":
        _, op, ln, rn = node
        left, right = _eval(ln, ctx), _eval(rn, ctx)
        if left is None or right is None:
            return None
        if op == "+":
            return left + right
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        # division
        if isinstance(right, pd.Series):
            zeros = right == 0
            ctx.row_div_zero += int(zeros.sum())
            return left / right.mask(zeros)
        if right == 0:
            ctx.scalar_div_zero = True
            return None
        return left / right
    # appel de fonction
    _, name, args = node
    if name == "nb":
        if args:
            raise FormulaError("NB() ne prend pas d'argument (nombre de lignes).")
        return float(len(ctx.df))
    if len(args) != 1:
        raise FormulaError(f"La fonction {name.upper()} attend exactement un argument.")
    if name in _COLUMN_FUNCS:
        if args[0][0] != "col":
            raise FormulaError(f"{name.upper()} attend une colonne, par exemple {name.upper()}([Colonne]).")
        series = ctx.df[_resolve(ctx.df, args[0][1])]
        return float(aggregate_series(series, _COLUMN_FUNCS[name]))
    inner = _eval(args[0], ctx)
    if not isinstance(inner, pd.Series):
        raise FormulaError(f"{name.upper()} attend une colonne ou un calcul sur des colonnes, par exemple {name.upper()}([Colonne]).")
    return aggregate_series(inner, _AGG_FUNCS[name])


def evaluate_formula(text: str, df: pd.DataFrame) -> FormulaResult:
    node = parse_formula(text)
    ctx = _Ctx(df)
    try:
        value = _eval(node, ctx)
    except RecursionError as exc:
        raise FormulaError("Formule trop complexe.") from exc
    if isinstance(value, pd.Series):
        raise FormulaError("Le résultat doit être une valeur unique : enveloppez les colonnes dans SOMME(...), MOYENNE(...), etc.")
    warnings = []
    if ctx.scalar_div_zero:
        warnings.append("Division par zéro : le résultat n'est pas défini.")
    if ctx.row_div_zero:
        warnings.append(f"{ctx.row_div_zero} ligne(s) avec une division par zéro ont été ignorées.")
    return FormulaResult(None if value is None else float(value), warnings, referenced_columns(node))


def validate_formula(text: str, df: pd.DataFrame) -> list[str]:
    """Vérifie syntaxe, colonnes et types sans calculer de vraie valeur. Retourne les colonnes utilisées."""
    return evaluate_formula(text, df.iloc[0:0]).columns
