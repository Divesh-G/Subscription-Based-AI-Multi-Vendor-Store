"""Step 1 of 2: add a Category foreign key and copy each shop's old category into it."""
import django.db.models.deletion
from django.db import migrations, models


def copy_category(apps, schema_editor):
    Vendor = apps.get_model("vendors", "Vendor")
    Category = apps.get_model("catalog", "Category")
    other = Category.objects.get(slug="other")
    for shop in Vendor.objects.all():
        shop.category = Category.objects.filter(slug=shop.main_category, parent__isnull=True).first() or other
        shop.save(update_fields=["category"])


class Migration(migrations.Migration):
    dependencies = [
        ("vendors", "0001_initial"),
        ("catalog", "0002_top_level_categories"),
    ]
    operations = [
        migrations.AddField(
            model_name="vendor",
            name="category",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="catalog.category"),
        ),
        migrations.RunPython(copy_category, migrations.RunPython.noop),
    ]
