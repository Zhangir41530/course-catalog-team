"""Errors of the service layer.

services.py raises these without knowing anything about HTTP; the REST layer
(problems.py) and the GraphQL layer (gql/) translate them in their own way.
"""


class ServiceError(Exception):
    kind = "error"

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


class NotFound(ServiceError):
    kind = "not_found"


class Conflict(ServiceError):
    kind = "conflict"


class Invalid(ServiceError):
    """A business-rule validation error that Pydantic cannot see (422)."""

    kind = "invalid"

    def __init__(self, code: str, detail: str, field: str) -> None:
        super().__init__(code, detail)
        self.field = field


class Unauthorized(ServiceError):
    kind = "unauthorized"

    def __init__(self, detail: str = "Sign-in is required, or the session has expired") -> None:
        super().__init__("unauthorized", detail)


class Forbidden(ServiceError):
    kind = "forbidden"

    def __init__(self, detail: str = "You do not have permission for this action") -> None:
        super().__init__("forbidden", detail)


class RateLimited(ServiceError):
    kind = "rate_limited"

    def __init__(self, retry_after: int, detail: str = "Too many attempts, try again later") -> None:
        super().__init__("rate-limited", detail)
        self.retry_after = retry_after


class TooLarge(ServiceError):
    kind = "too_large"


class UnsupportedType(ServiceError):
    kind = "unsupported_type"


class BadGateway(ServiceError):
    """The AI answered, but not in the shape we asked for (502)."""

    kind = "bad_gateway"


class Unavailable(ServiceError):
    """A service we depend on does not answer (503)."""

    kind = "unavailable"
