"""Unique slugs for any model with a `slug` field."""
from django.utils.text import slugify


def unique_slug(model, text, exclude_pk=None, max_length=80, fallback="item"):
    """slugify(text), then add -2, -3, ... until no other row of `model` uses it."""
    base = slugify(text)[:max_length].strip("-") or fallback
    slug, n = base, 2
    taken = model.objects.exclude(pk=exclude_pk)
    while taken.filter(slug=slug).exists():
        slug, n = f"{base}-{n}", n + 1
    return slug
