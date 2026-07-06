"""Business-layer exceptions; converted to the matching HTTP response by the
global handler registered in main.py.

The services/ layer only raises these exceptions and does not depend directly
on FastAPI's HTTPException.
"""


class DomainError(Exception):
    status_code = 400

    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


class InvalidInputError(DomainError):
    status_code = 400


class AuthError(DomainError):
    status_code = 401


class ForbiddenError(DomainError):
    status_code = 403


class NotFoundError(DomainError):
    status_code = 404


class AccountLockedError(DomainError):
    status_code = 423
