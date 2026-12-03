from domain.errors import AuthenticationError, PermissionDeniedError


def require_login(user):
    if user is None:
        raise AuthenticationError("Debe iniciar sesión para realizar esta acción.")
    return user


def require_admin(user):
    require_login(user)
    if not user.can_manage_catalog():
        raise PermissionDeniedError("Acceso denegado: esta acción es solo para el administrador.")
    return user


def require_customer(user):
    require_login(user)
    if user.can_manage_catalog():
        raise PermissionDeniedError("Esta acción es solo para clientes.")
    return user
