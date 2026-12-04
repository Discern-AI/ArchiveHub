from django.db import migrations

CATEGORIES = [
    ("brick-walls", "Brick walls", "Stuck on an ancestor? Describe what you've tried."),
    ("photo-identification", "Photo identification", "Dating and identifying old photos."),
    ("pubs-and-breweries", "Pubs and breweries", "Inns, licensees, breweries and beerhouses."),
    ("military-records", "Military records", "Service records, medals, regiments and memorials."),
    ("local-areas", "Local areas", "Streets, villages, towns and parishes."),
    ("research-methods", "Research methods", "Archives, record types and how to use them."),
]


def seed(apps, schema_editor):
    Category = apps.get_model("community", "Category")
    for i, (slug, name, description) in enumerate(CATEGORIES):
        Category.objects.get_or_create(
            slug=slug, defaults={"name": name, "description": description, "order": i}
        )
    Group = apps.get_model("auth", "Group")
    Group.objects.get_or_create(name="Moderators")


class Migration(migrations.Migration):
    dependencies = [("community", "0001_initial"), ("auth", "0012_alter_user_first_name_max_length")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
