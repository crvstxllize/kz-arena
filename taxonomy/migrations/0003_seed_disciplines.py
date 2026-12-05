from django.db import migrations

DISCIPLINES = {
    "football": "Футбол", "basketball": "Баскетбол", "athletics": "Легкая атлетика",
    "volleyball": "Волейбол", "boxing": "Бокс", "wrestling": "Борьба", "hockey": "Хоккей",
    "futsal": "Футзал", "tennis": "Теннис", "cs2": "CS2", "dota2": "Dota 2", "pubg": "PUBG",
}


def seed(apps, schema_editor):
    discipline = apps.get_model("taxonomy", "Discipline").objects.using(schema_editor.connection.alias)
    for code, name in DISCIPLINES.items():
        discipline.get_or_create(code=code, defaults={"name": name})


class Migration(migrations.Migration):
    dependencies = [("taxonomy", "0002_discipline")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
