"""Step 2 of 2: drop the old text column and give the foreign key its final name."""
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("vendors", "0002_vendor_category_fk")]
    operations = [
        migrations.RemoveField(model_name="vendor", name="main_category"),
        migrations.RenameField(model_name="vendor", old_name="category", new_name="main_category"),
        migrations.AlterField(
            model_name="vendor",
            name="main_category",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="vendors", to="catalog.category"),
        ),
    ]
