"""Starting synonym list: Romanized Nepali and common alternative words. Admins can add more."""
from django.db import migrations

PAIRS = [
    # Romanized Nepali -> catalog word
    ("jutta", "shoes"), ("jutta", "shoe"), ("juttaa", "shoes"),
    ("kapada", "clothes"), ("kapada", "clothing"), ("kapda", "clothes"), ("kapda", "clothing"),
    ("chappal", "sandals"), ("chappal", "slippers"),
    ("chiya", "tea"), ("kitab", "book"), ("kitab", "books"), ("ghadi", "watch"),
    ("jhola", "bag"), ("topi", "cap"), ("topi", "hat"), ("sal", "shawl"), ("pashmina", "shawl"),
    ("chamal", "rice"), ("daal", "lentils"), ("dal", "lentils"), ("masala", "spices"), ("tarkari", "vegetables"),
    ("bhanda", "utensils"), ("bhada", "utensils"), ("chulo", "stove"),
    # English alternatives
    ("mobile", "phone"), ("mobile", "smartphone"), ("cellphone", "phone"), ("fone", "phone"),
    ("saree", "sari"), ("tv", "television"), ("fridge", "refrigerator"),
    ("earphone", "earphones"), ("earphones", "earbuds"), ("headphone", "headphones"),
    ("sneakers", "shoes"), ("trainers", "shoes"),
]


def add(apps, schema_editor):
    Synonym = apps.get_model("search", "Synonym")
    for term, maps_to in PAIRS:
        Synonym.objects.get_or_create(term=term, maps_to=maps_to)


def remove(apps, schema_editor):
    Synonym = apps.get_model("search", "Synonym")
    for term, maps_to in PAIRS:
        Synonym.objects.filter(term=term, maps_to=maps_to).delete()


class Migration(migrations.Migration):
    dependencies = [("search", "0001_initial")]
    operations = [migrations.RunPython(add, remove)]
