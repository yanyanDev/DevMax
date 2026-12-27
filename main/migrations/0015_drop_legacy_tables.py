from django.db import migrations


LEGACY_TABLES = [
    "badges",
    "comment_votes",
    "comments",
    "communities",
    "community_members",
    "follows",
    "moderation_reports",
    "notifications",
    "post_tags",
    "post_votes",
    "posts",
    "profiles",
    "saved_posts",
    "tags",
    "user_badges",
    "users",
]


def drop_legacy_tables(apps, schema_editor):
    # Only the original Supabase database ever had these tables.
    if schema_editor.connection.vendor != "postgresql":
        return
    for table_name in LEGACY_TABLES:
        schema_editor.execute(f'DROP TABLE IF EXISTS "{table_name}" CASCADE;')


class Migration(migrations.Migration):

    dependencies = [
        ("main", "0014_post_accepted_comment"),
    ]

    operations = [
        migrations.RunPython(drop_legacy_tables, migrations.RunPython.noop),
    ]
