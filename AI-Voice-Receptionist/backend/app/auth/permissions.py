
from collections.abc import Iterable


VALID_ROLES = {"student", "receptionist", "admin"}


class AuthorizationError(PermissionError):
    """Raised when a user does not have the required permission."""


def has_role(user: dict, required_role: str) -> bool:
    """Check whether an authenticated user has a specific role."""

    if not isinstance(user, dict):
        return False

    if required_role not in VALID_ROLES:
        return False

    roles = user.get("roles", [])

    if not isinstance(roles, (list, tuple, set)):
        return False

    return required_role in roles


def has_any_role(user: dict, required_roles: Iterable[str]) -> bool:
    """Check whether a user has at least one of the specified roles."""

    if not isinstance(user, dict):
        return False

    roles = user.get("roles", [])

    if not isinstance(roles, (list, tuple, set)):
        return False

    allowed_roles = set(required_roles)

    if not allowed_roles.issubset(VALID_ROLES):
        return False

    return bool(set(roles) & allowed_roles)


def require_role(user: dict, required_role: str) -> None:
    """Allow access only when the user has the required role."""

    if not has_role(user, required_role):
        raise AuthorizationError(
            f"Access denied. Required role: {required_role}"
        )


def require_any_role(user: dict, required_roles: Iterable[str]) -> None:
    """Allow access when the user has at least one required role."""

    if not has_any_role(user, required_roles):
        raise AuthorizationError("Access denied. Insufficient permissions.")
