"""Domain errors. The HTTP layer maps each one to a status code in a single place.

``detail`` is a sentence a person can act on. It may hold ``{placeholders}``: the response carries the
sentence and its values apart as well, so that the pages can show it in the reader's language.
"""


class AppError(Exception):
    status = 400
    detail = "The request could not be completed."

    def __init__(self, detail: str | None = None, headers: dict | None = None, **values: object):
        self.message = detail or self.detail
        self.values = values
        self.detail = self.message.format(**values)
        super().__init__(self.detail)
        self.headers = headers


class AuthenticationError(AppError):
    status = 401
    detail = "Please sign in again."


class PermissionDeniedError(AppError):
    status = 403
    detail = "Your account is not allowed to do this. Ask an administrator."


class NotFoundError(AppError):
    status = 404
    detail = "That could not be found. It may have been removed."


class ConflictError(AppError):
    status = 409
    detail = "That already exists."


class InvalidInputError(AppError):
    status = 422
    detail = "Please check what you entered."


class UnavailableError(AppError):
    status = 503
    detail = "This is not available right now. Please try again later."


class RateLimitedError(AppError):
    status = 429
    detail = "Too many requests. Please wait a moment and try again."
