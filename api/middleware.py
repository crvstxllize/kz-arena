from django.views.csrf import csrf_failure as default_csrf_failure

from .utils import json_error


def csrf_failure(request, reason=""):
    if request.path.startswith("/api/"):
        if not request.user.is_authenticated and not request.path.startswith("/api/auth/"):
            return json_error("unauthenticated", "Войдите в аккаунт.", status=401)
        return json_error("csrf_failed", "Обновите CSRF-токен и повторите запрос.", status=403)
    return default_csrf_failure(request, reason)


class JsonApiErrors:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith("/api/") and response.status_code >= 400 and not response.get("Content-Type", "").startswith("application/json"):
            status = response.status_code
            codes = {400: "invalid_request", 403: "forbidden", 404: "not_found", 405: "method_not_allowed"}
            return json_error(codes.get(status, "server_error"), "Запрос не выполнен.", status=status)
        return response
