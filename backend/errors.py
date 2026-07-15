"""Application exceptions."""


class AppError(Exception):
    """Base exception with an HTTP status and machine-readable code."""

    def __init__(self, message: str, status_code: int = 400, code: str = "app_error") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class CredentialsError(AppError):
    """Raised when a YouTube request lacks usable credentials."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=401, code="credentials_error")


class OAuthFlowError(AppError):
    """Raised when the local Google OAuth flow cannot complete."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=400, code="oauth_flow_error")


class NotFoundError(AppError):
    """Raised when a requested YouTube resource cannot be found."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=404, code="not_found")


class YouTubeApiError(AppError):
    """Raised when YouTube returns an API error."""

    def __init__(self, message: str, status_code: int = 502, code: str = "youtube_api_error") -> None:
        super().__init__(message, status_code=status_code, code=code)
