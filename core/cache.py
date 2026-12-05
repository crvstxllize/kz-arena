import hashlib
import json
import uuid

from django.core.cache import cache
from django.db import transaction


def versioned(namespace, parameters, ttl, compute):
    version_key = f"{namespace}:version"
    version = cache.get(version_key)
    if version is None:
        candidate = uuid.uuid4().hex
        cache.add(version_key, candidate, timeout=None)
        version = cache.get(version_key)
    if version is None:
        return compute()
    raw = json.dumps(parameters, sort_keys=True, ensure_ascii=False).encode()
    key = f"{namespace}:v{version}:{hashlib.sha256(raw).hexdigest()}"
    result = cache.get(key)
    if result is None:
        result = compute()
        cache.set(key, result, ttl)
    return result


def invalidate(*namespaces):
    def commit():
        for namespace in namespaces:
            cache.set(f"{namespace}:version", uuid.uuid4().hex, timeout=None)
    transaction.on_commit(commit)


def cache_public_news(view):
    from functools import wraps
    from django.conf import settings
    from django.http import HttpResponse
    from django.utils.cache import patch_vary_headers

    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if request.method != "GET" or settings.SESSION_COOKIE_NAME in request.COOKIES or "messages" in request.COOKIES:
            return view(request, *args, **kwargs)

        def render_page():
            response = view(request, *args, **kwargs)
            return response.content, response.status_code, response["Content-Type"]

        content, status, content_type = versioned(
            "articles", (request.get_full_path(), request.get_host(), request.scheme), 60, render_page,
        )
        response = HttpResponse(content, status=status, content_type=content_type)
        patch_vary_headers(response, ("Cookie",))
        return response

    return wrapped
