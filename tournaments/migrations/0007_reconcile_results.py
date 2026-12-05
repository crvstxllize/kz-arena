from django.db import migrations, models


def reconcile(apps, schema_editor):
    Match = apps.get_model("tournaments", "Match")
    Result = apps.get_model("tournaments", "MatchResult")
    db = schema_editor.connection.alias
    matches = Match.objects.using(db).filter(status="finished", score_home__isnull=False, score_away__isnull=False)
    for match in matches.iterator():
        home, away = match.score_home, match.score_away
        winner = None if home == away else (match.home_team_id if home > away else match.away_team_id)
        Result.objects.using(db).update_or_create(
            match_id=match.pk, defaults={"score_a": home, "score_b": away, "winner_id": winner}
        )


class Migration(migrations.Migration):
    dependencies = [("tournaments", "0006_alter_match_options_alter_matchresult_options_and_more")]
    operations = [
        migrations.AddIndex("match", models.Index(fields=["start_datetime"], name="match_start_time_idx")),
        migrations.RunPython(reconcile, migrations.RunPython.noop),
    ]
