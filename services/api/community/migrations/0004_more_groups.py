"""Four more starting forum groups, so there's somewhere for most conversations,
including a casual one (16 Dec 2026)."""

from django.db import migrations

GROUPS = [
    ("genealogy", "Genealogy",
     "Family history help: trees, records and where to look next.", "records"),
    ("casual", "Casual", "Say hello, share a find, or chat about anything old.", "other"),
    ("trades-and-occupations", "Trades and occupations",
     "What people did for a living, and the records it left.", "subject"),
    ("maps-and-old-places", "Maps and old places",
     "Old maps, lost places, boundaries and place names.", "subject"),
]  # fmt: skip


def seed(apps, schema_editor):
    Category = apps.get_model("community", "Category")
    start = Category.objects.count()
    for i, (slug, name, description, topic) in enumerate(GROUPS):
        Category.objects.get_or_create(
            slug=slug,
            defaults={"name": name, "description": description, "topic": topic,
                      "order": start + i},
        )  # fmt: skip


def unseed(apps, schema_editor):
    Category = apps.get_model("community", "Category")
    slugs = [g[0] for g in GROUPS]
    # Only remove a group nobody has posted in.
    Category.objects.filter(slug__in=slugs, threads__isnull=True).delete()


class Migration(migrations.Migration):
    dependencies = [("community", "0003_communities")]
    operations = [migrations.RunPython(seed, unseed)]
