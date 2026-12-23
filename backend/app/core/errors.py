"""Erreurs destinées à l'utilisateur (messages en français)."""


class UserFacingError(Exception):
    """Erreur dont le message peut être affiché tel quel dans l'interface."""


class FilterError(UserFacingError):
    pass


class KpiError(UserFacingError):
    pass


class FormulaError(UserFacingError):
    pass


class ChartError(UserFacingError):
    pass
