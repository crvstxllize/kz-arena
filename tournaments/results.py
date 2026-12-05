from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Match, MatchResult


def winner_id(match, home, away):
    if home == away:
        return None
    return match.home_team_id if home > away else match.away_team_id


@transaction.atomic
def record_result(match_id, home, away, *, require_new=False):
    if type(home) is not int or type(away) is not int or not 0 <= home <= 2147483647 or not 0 <= away <= 2147483647:
        raise ValidationError("Счёт должен содержать два неотрицательных целых числа.")
    match = Match.objects.select_for_update().get(pk=match_id)
    if require_new and MatchResult.objects.filter(match=match).exists():
        raise ValidationError("Результат матча уже записан.")
    match.status = Match.STATUS_FINISHED
    match.score_home = home
    match.score_away = away
    match.save(update_fields=["status", "score_home", "score_away", "updated_at"])
    return MatchResult.objects.get(match=match)


@transaction.atomic
def remove_result(match_id):
    match = Match.objects.select_for_update().get(pk=match_id)
    match.status = Match.STATUS_UPCOMING
    match.score_home = None
    match.score_away = None
    match.save(update_fields=["status", "score_home", "score_away", "updated_at"])
