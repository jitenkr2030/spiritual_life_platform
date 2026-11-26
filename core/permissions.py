from rest_framework import permissions


def get_user_role(user):
    if not user or not user.is_authenticated:
        return None
    if user.is_superuser:
        return "admin"
    profile = getattr(user, "profile", None)
    return profile.role if profile else "customer"


def is_admin_user(user):
    return bool(user and user.is_authenticated and (user.is_superuser or user.is_staff or get_user_role(user) == "admin"))


class IsAdminRole(permissions.BasePermission):
    def has_permission(self, request, view):
        return is_admin_user(request.user)


class HasRolePermission(permissions.BasePermission):
    """Allow access only to users whose profile role is in view.allowed_roles (or admins)."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if is_admin_user(request.user):
            return True
        allowed = getattr(view, "allowed_roles", ())
        return get_user_role(request.user) in allowed


class IsRoleOrReadOnly(permissions.BasePermission):
    """Public read, restricted write to allowed roles or admins."""

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        if not request.user or not request.user.is_authenticated:
            return False
        if is_admin_user(request.user):
            return True
        allowed = getattr(view, "allowed_roles", ())
        if not allowed:
            return True
        return get_user_role(request.user) in allowed


class IsOwnerOrAdmin(permissions.BasePermission):
    """Checks common ownership attributes on model instances."""

    owner_attrs = ("user", "owner", "buyer", "author", "created_by", "donor", "organizer", "requester", "follower")

    def has_object_permission(self, request, view, obj):
        if is_admin_user(request.user):
            return True
        for attr in self.owner_attrs:
            val = getattr(obj, attr, None)
            if val is not None:
                if val == request.user:
                    return True
                nested_user = getattr(val, "user", None) or getattr(val, "owner", None)
                if nested_user == request.user:
                    return True
        for nested_attr in ("operator", "artist", "seller", "event", "package", "departure", "temple"):
            nested = getattr(obj, nested_attr, None)
            if nested is not None:
                for owner_attr in ("owner", "user", "organizer"):
                    if getattr(nested, owner_attr, None) == request.user:
                        return True
        return False
