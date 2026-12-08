"""Errors raised by the CRM. Each carries the FR ID that the rule comes from."""


class CRMError(Exception):
    def __init__(self, message: str, fr: str | None = None):
        super().__init__(f"[{fr}] {message}" if fr else message)
        self.fr = fr


class ValidationError(CRMError):
    """Input data is missing or malformed."""


class BusinessRuleError(CRMError):
    """The action is not allowed by a business rule."""


class PermissionDenied(CRMError):
    """The actor's role may not perform the action (FR-AUD-002)."""


class NotFound(CRMError):
    """No record with that id."""
