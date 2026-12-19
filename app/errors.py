class DomainError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        details: list[dict[str, str]] | None = None,
    ):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or []


def invalid(
    field: str,
    message: str,
    code: str = "VALIDATION_ERROR",
) -> DomainError:
    return DomainError(
        code,
        message,
        [
            {
                "field": field,
                "issue": "business_rule",
                "message": message,
            }
        ],
    )


def not_found(message: str) -> DomainError:
    return DomainError("NOT_FOUND", message)


def forbidden(
    message: str = "Недостаточно прав для операции",
) -> DomainError:
    return DomainError("FORBIDDEN", message)


def unauthorized() -> DomainError:
    return DomainError(
        "UNAUTHORIZED",
        "Неверные учётные данные или токен",
    )