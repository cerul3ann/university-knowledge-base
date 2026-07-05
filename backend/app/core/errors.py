"""Domain exceptions and unified JSON error handling."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    """Base application error carrying an HTTP status code and message.

    :param message: Human-readable error description shown to the client.
    :param status_code: HTTP status code to return.
    """

    def __init__(self, message: str, status_code: int = 400) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class ValidationError(AppError):
    """Raised when user input fails validation (HTTP 400)."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=status.HTTP_400_BAD_REQUEST)


class NotFoundError(AppError):
    """Raised when a requested resource does not exist (HTTP 404)."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=status.HTTP_404_NOT_FOUND)


class AuthError(AppError):
    """Raised when authentication is missing or invalid (HTTP 401)."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=status.HTTP_401_UNAUTHORIZED)


class ConflictError(AppError):
    """Raised when a resource conflicts with existing state (HTTP 409)."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=status.HTTP_409_CONFLICT)


class UnprocessableEntityError(AppError):
    """Raised when a request is well-formed but semantically invalid (HTTP 422).

    Used for field-level validation (e.g. username or password length) so the
    client receives a clear, human-readable message instead of a raw parser
    error.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)


def _error_response(status_code: int, message: str) -> JSONResponse:
    """Build a JSON error body in a single, consistent shape.

    :param status_code: HTTP status code to return.
    :param message: Error message for the client.
    :returns: A :class:`JSONResponse` with ``{"error": {...}}`` payload.
    """
    return JSONResponse(
        status_code=status_code,
        content={"error": {"status_code": status_code, "message": message}},
    )


def register_error_handlers(app: FastAPI) -> None:
    """Attach exception handlers that emit a uniform JSON error format.

    :param app: The FastAPI application instance to configure.
    """

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return _error_response(exc.status_code, exc.message)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return _error_response(exc.status_code, str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {"msg": "Invalid request"}
        message = first.get("msg", "Invalid request")
        return _error_response(status.HTTP_400_BAD_REQUEST, message)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        # Internal details are intentionally hidden from the client response.
        return _error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "Внутренняя ошибка сервера"
        )
