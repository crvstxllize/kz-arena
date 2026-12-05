from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import migrations


def configure_search(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute("""
        CREATE FUNCTION arena_article_search_vector() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            NEW.search_vector :=
                setweight(to_tsvector('russian', NEW.title) || to_tsvector('simple', NEW.title), 'A') ||
                setweight(to_tsvector('russian', NEW.excerpt) || to_tsvector('simple', NEW.excerpt), 'B') ||
                setweight(to_tsvector('russian', NEW.content) || to_tsvector('simple', NEW.content), 'C');
            RETURN NEW;
        END
        $$;
        CREATE TRIGGER arena_article_search_refresh
          BEFORE INSERT OR UPDATE OF title, excerpt, content ON articles_article
          FOR EACH ROW EXECUTE FUNCTION arena_article_search_vector();
        UPDATE articles_article SET title = title;
        CREATE INDEX article_search_gin ON articles_article USING GIN (search_vector);
    """)


def uninstall_search(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("""
            DROP INDEX article_search_gin;
            DROP TRIGGER arena_article_search_refresh ON articles_article;
            DROP FUNCTION arena_article_search_vector();
        """)


class Migration(migrations.Migration):
    dependencies = [("articles", "0004_alter_article_discipline")]
    operations = [
        migrations.AddField("article", "search_vector", SearchVectorField(null=True, editable=False)),
        migrations.SeparateDatabaseAndState(
            database_operations=[migrations.RunPython(configure_search, uninstall_search)],
            state_operations=[migrations.AddIndex("article", GinIndex(fields=["search_vector"], name="article_search_gin"))],
        ),
    ]
