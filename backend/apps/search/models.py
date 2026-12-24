"""Search synonyms (algorithm 3, step 2). Data, edited in the Django admin; the starting list
comes from migration 0002. Each row works both ways: 'jutta' finds 'shoes' and 'shoes' finds 'jutta'."""
from django.db import models


class Synonym(models.Model):
    term = models.CharField(max_length=40, help_text="What people type, e.g. jutta (lowercase)")
    maps_to = models.CharField(max_length=40, help_text="The word in our catalog, e.g. shoes")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["term", "maps_to"]
        constraints = [models.UniqueConstraint(fields=["term", "maps_to"], name="unique_synonym")]

    def __str__(self):
        return f"{self.term} = {self.maps_to}"

    def save(self, *args, **kwargs):
        self.term, self.maps_to = self.term.strip().lower(), self.maps_to.strip().lower()
        super().save(*args, **kwargs)


class IndexVersion(models.Model):
    """One row. Its token changes whenever a product, category, shop or synonym changes, so every
    server process can see that its in-memory search index is out of date and rebuild it."""
    token = models.CharField(max_length=32)
    changed_at = models.DateTimeField(auto_now=True)
