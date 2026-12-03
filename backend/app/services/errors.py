"""Erros de regra de negócio. Os serviços os levantam sem conhecer HTTP; o `main.py` os traduz
para a resposta `{"detail": ...}` com o status certo."""


class DomainError(Exception):
    status_code = 400

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class NotFound(DomainError):
    status_code = 404


class Conflict(DomainError):
    status_code = 409


class Invalid(DomainError):
    status_code = 422


class Unavailable(DomainError):
    """Serviço externo desligado, mal configurado ou fora do ar."""

    status_code = 503
