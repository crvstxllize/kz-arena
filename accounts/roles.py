from django.contrib.auth.models import Group, Permission
from django.db import transaction

EDITORS_GROUP_NAME = "Editors"


def is_admin(user):
    if not user or not user.is_authenticated:
        return False
    return user.is_superuser or user.is_staff


def is_editor(user):
    if not user or not user.is_authenticated:
        return False
    return (not is_admin(user)) and user.groups.filter(name=EDITORS_GROUP_NAME).exists()


def can_manage_users(user):
    return is_admin(user)


def can_edit_articles(user):
    return is_admin(user) or is_editor(user)


def get_role_key(user):
    if is_admin(user):
        return "admin"
    if is_editor(user):
        return "editor"
    return "user"


def get_role_label(user):
    role = get_role_key(user)
    if role == "admin":
        return "Администратор"
    if role == "editor":
        return "Редактор"
    return "Пользователь"



ADMIN_APP_LABELS = ("taxonomy", "articles", "teams", "tournaments", "comments", "interactions")


def portal_admin_group():
    admins, _ = Group.objects.get_or_create(name="Portal administrators")
    admins.permissions.set(Permission.objects.filter(content_type__app_label__in=ADMIN_APP_LABELS))
    return admins


@transaction.atomic
def set_user_role(user, role):
    if role not in {"admin", "editor", "user"}:
        raise ValueError("Unknown role.")
    editors, _ = Group.objects.get_or_create(name=EDITORS_GROUP_NAME)
    admins = portal_admin_group()
    user.is_staff = role == "admin"
    user.is_superuser = False
    user.save(update_fields=["is_staff", "is_superuser"])
    user.groups.remove(editors, admins)
    if role == "editor":
        user.groups.add(editors)
    elif role == "admin":
        user.groups.add(admins)
