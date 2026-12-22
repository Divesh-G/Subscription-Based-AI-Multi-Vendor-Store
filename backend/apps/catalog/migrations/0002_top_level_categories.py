"""Create the top-level aisles. Vendors pick one of these when they apply (V1).

The slugs match the old Vendor.main_category choices, so existing shops keep
their category when that field becomes a foreign key (vendors 0002/0003).
Sub-categories and spec templates are added by the admin (A5) or seed_catalog.
"""
from django.db import migrations

TOP_LEVEL = [
    # slug, name, Nepali name
    ("fashion", "Fashion and clothing", "कपडा"),
    ("electronics", "Electronics", "इलेक्ट्रोनिक्स"),
    ("home", "Home and living", "घर सामान"),
    ("beauty", "Beauty", "सौन्दर्य"),
    ("groceries", "Groceries", "किराना"),
    ("sports", "Sports and lifestyle", "खेलकुद"),
    ("accessories", "Accessories", "सामान"),
    ("other", "Everything else", "अन्य"),
]


def create(apps, schema_editor):
    Category = apps.get_model("catalog", "Category")
    for sort, (slug, name, name_np) in enumerate(TOP_LEVEL):
        Category.objects.get_or_create(slug=slug, defaults={"name": name, "name_np": name_np, "sort": sort})


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]
    operations = [migrations.RunPython(create, migrations.RunPython.noop)]
