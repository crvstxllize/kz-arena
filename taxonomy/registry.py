from django.core.cache import cache
from django.db import transaction


def discipline_choices(defaults, *, include_inactive=False):
    from taxonomy.models import Discipline

    entries = cache.get("taxonomy:disciplines")
    if entries is None:
        entries = list(Discipline.objects.order_by("name").values_list("code", "name", "is_active"))
        cache.set("taxonomy:disciplines", entries, 300)
    labels = dict(defaults)
    for code, name, active in entries:
        if active or include_inactive:
            labels[code] = name
        else:
            labels.pop(code, None)
    return list(labels.items())


def invalidate_disciplines():
    transaction.on_commit(lambda: cache.delete("taxonomy:disciplines"))
