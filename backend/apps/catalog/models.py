"""Catalog: categories with spec templates, products, variants and images."""
from django.conf import settings
from django.db import models

from apps.common.slugs import unique_slug


class Category(models.Model):
    """Two-level tree: top-level aisles (Electronics) and sub-categories (Mobile phones)."""

    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    name = models.CharField(max_length=60)
    name_np = models.CharField("Nepali name", max_length=60, blank=True)
    slug = models.SlugField(max_length=70, unique=True)
    sort = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.path

    @property
    def path(self):
        """'Electronics / Mobile phones'."""
        return f"{self.parent.name} / {self.name}" if self.parent_id else self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Category, self.name, exclude_pk=self.pk, max_length=60, fallback="category")
        super().save(*args, **kwargs)

    def subtree_ids(self):
        """This category and all categories below it."""
        ids, frontier = [self.pk], [self.pk]
        while frontier:
            frontier = list(Category.objects.filter(parent_id__in=frontier).values_list("pk", flat=True))
            ids += frontier
        return ids

    def template_fields(self):
        """Spec fields for products in this category: its own template, else the nearest parent's."""
        node = self
        while node is not None:
            template = SpecTemplate.objects.filter(category=node).first()
            if template:
                return template.fields
            node = node.parent
        return []


class SpecTemplate(models.Model):
    """Admin-defined spec fields for one category (A5). Format: see specs.py."""

    category = models.OneToOneField(Category, on_delete=models.CASCADE, related_name="spec_template")
    fields = models.JSONField(default=list)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    def __str__(self):
        return f"Spec template: {self.category.path}"


class ProductGroup(models.Model):
    """Listings from different vendors that are the same item. Filled by offer matching (Step 11)."""

    canonical_title = models.CharField(max_length=160)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="groups")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.canonical_title


class Product(models.Model):
    """One vendor's listing. `specs` holds the template's text and number fields (JSONB)."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        FLAGGED = "flagged", "Flagged"

    vendor = models.ForeignKey("vendors.Vendor", on_delete=models.CASCADE, related_name="products")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    group = models.ForeignKey(ProductGroup, null=True, blank=True, on_delete=models.SET_NULL, related_name="products")
    title = models.CharField(max_length=160)
    slug = models.SlugField(max_length=90, unique=True)
    description = models.TextField(blank=True, max_length=4000)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    mrp = models.DecimalField("MRP", max_digits=10, decimal_places=2, null=True, blank=True)
    stock = models.PositiveIntegerField(default=0)
    specs = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    # Kept up to date by apps/reviews/services.refresh_rating: mean of visible reviews and how many.
    rating_avg = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    rating_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "category"]), models.Index(fields=["price"])]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Product, self.title, exclude_pk=self.pk, max_length=80, fallback="product")
        super().save(*args, **kwargs)


class Variant(models.Model):
    """An option the buyer chooses, e.g. key='colour', value='Graphite'."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    key = models.CharField(max_length=30)
    value = models.CharField(max_length=40)
    sort = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["key", "sort"]
        constraints = [models.UniqueConstraint(fields=["product", "key", "value"], name="unique_variant_value")]

    def __str__(self):
        return f"{self.key}: {self.value}"


class ProductImage(models.Model):
    """A product photo (4:5 portrait works best). The first by `sort` is the cover."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/%Y/%m/")
    sort = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort", "id"]
