"""python manage.py seed_catalog

Adds sub-categories and starting spec templates (safe to run again; existing
templates are left alone unless --reset-templates). Weights come from
docs/ALGORITHMS.md #4 and stay editable by the admin on A5.
"""
from django.core.management.base import BaseCommand

from apps.catalog.models import Category, SpecTemplate
from apps.catalog.specs import validate_template


def f(key, label, type_, required=False, weight=0, compare=False, unit=""):
    return {"key": key, "label": label, "type": type_, "required": required,
            "match_weight": weight, "use_in_compare": compare, "unit": unit}


CATALOG = {
    "electronics": [
        ("Mobile phones", "मोबाइल", [
            f("brand", "Brand", "text", True, 30, True),
            f("model", "Model", "text", True, 30, True),
            f("ram", "RAM", "number", True, 15, True, "GB"),
            f("storage", "Storage", "number", True, 15, True, "GB"),
            f("battery", "Battery", "number", False, 5, True, "mAh"),
            f("camera", "Main camera", "number", False, 0, True, "MP"),
            f("colour", "Colour", "variant"),
        ]),
        ("Laptops", "ल्यापटप", [
            f("brand", "Brand", "text", True, 30, True),
            f("model", "Model", "text", True, 30, True),
            f("processor", "Processor", "text", True, 10, True),
            f("ram", "RAM", "number", True, 15, True, "GB"),
            f("storage", "Storage", "number", True, 15, True, "GB"),
            f("screen", "Screen size", "number", False, 0, True, "inch"),
            f("colour", "Colour", "variant"),
        ]),
        ("Audio", "अडियो", [
            f("brand", "Brand", "text", True, 35, True),
            f("model", "Model", "text", True, 35, True),
            f("battery_hours", "Battery life", "number", False, 10, True, "hours"),
            f("colour", "Colour", "variant"),
        ]),
    ],
    "fashion": [
        ("Clothing", "लुगा", [
            f("brand", "Brand", "text", False, 20, False),
            f("material", "Material", "text", True, 20, True),
            f("size", "Size", "variant"),
            f("colour", "Colour", "variant"),
        ]),
        ("Shoes", "जुत्ता", [
            f("brand", "Brand", "text", False, 30, True),
            f("material", "Material", "text", False, 10, True),
            f("size", "Size", "variant"),
            f("colour", "Colour", "variant"),
        ]),
    ],
    "home": [("Kitchen", "भान्सा", [f("material", "Material", "text", True, 20, True), f("capacity", "Capacity", "number", False, 20, True, "ml")])],
    "groceries": [("Tea and coffee", "चिया र कफी", [f("brand", "Brand", "text", False, 30, True), f("weight", "Net weight", "number", True, 30, True, "g")])],
}


class Command(BaseCommand):
    help = "Create sub-categories and starting spec templates."

    def add_arguments(self, parser):
        parser.add_argument("--reset-templates", action="store_true", help="Overwrite templates that already exist.")

    def handle(self, *args, reset_templates=False, **options):
        made = templates = 0
        for parent_slug, children in CATALOG.items():
            parent = Category.objects.get(slug=parent_slug)
            for sort, (name, name_np, fields) in enumerate(children):
                cat, created = Category.objects.get_or_create(parent=parent, name=name, defaults={"name_np": name_np, "sort": sort})
                made += created
                cleaned, errors = validate_template(fields)
                assert not errors, errors
                exists = SpecTemplate.objects.filter(category=cat).exists()
                if not exists or reset_templates:
                    SpecTemplate.objects.update_or_create(category=cat, defaults={"fields": cleaned})
                    templates += 1
        self.stdout.write(self.style.SUCCESS(f"{made} categories created, {templates} templates written."))
