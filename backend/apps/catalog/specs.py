"""Spec templates and product specs (pure Python, no Django imports).

A category's spec template is a list of fields, stored as JSONB:

    {"key": "ram", "label": "RAM", "type": "number", "required": true,
     "match_weight": 15, "use_in_compare": true, "unit": "GB"}

type:
    text     free text, e.g. brand, model
    number   a number, e.g. RAM in GB; compared by closeness in Step 11
    variant  an option the buyer picks, e.g. colour; stored as Variant rows,
             never decides whether two listings are the same product (weight 0)

match_weight is a percentage used by offer matching (docs/ALGORITHMS.md #4);
weights are normalised there, so they do not have to add up to 100 here.
"""
import re

FIELD_TYPES = ("text", "number", "variant")
KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,29}$")
TEXT_MAX = 120
VARIANT_MAX = 40


def _as_bool(value):
    return value is True or str(value).strip().lower() in ("true", "1", "yes")


def validate_template(fields):
    """Check a template sent by the admin (A5).

    Returns (cleaned_fields, errors). `errors` maps the row index to a message.
    """
    if not isinstance(fields, list):
        return [], {"fields": "Template must be a list of fields."}
    cleaned, errors, seen = [], {}, set()
    for i, raw in enumerate(fields):
        if not isinstance(raw, dict):
            errors[i] = "Each field must be an object."
            continue
        key = str(raw.get("key", "")).strip()
        label = str(raw.get("label", "")).strip()
        ftype = raw.get("type")
        try:
            weight = float(raw.get("match_weight", 0) or 0)
        except (TypeError, ValueError):
            weight = -1
        if not KEY_RE.match(key):
            errors[i] = "Key must start with a letter and use only a-z, 0-9 and _ (max 30)."
        elif key in seen:
            errors[i] = f"Key '{key}' is used twice."
        elif not label:
            errors[i] = "Label is required."
        elif ftype not in FIELD_TYPES:
            errors[i] = f"Type must be one of {', '.join(FIELD_TYPES)}."
        elif not 0 <= weight <= 100:
            errors[i] = "Match weight must be between 0 and 100."
        elif ftype == "variant" and weight != 0:
            errors[i] = "Variant fields (like colour) must have match weight 0."
        if i in errors:
            continue
        seen.add(key)
        cleaned.append({
            "key": key,
            "label": label[:60],
            "type": ftype,
            "required": _as_bool(raw.get("required", False)),
            "match_weight": int(weight) if weight.is_integer() else weight,
            "use_in_compare": _as_bool(raw.get("use_in_compare", False)),
            "unit": str(raw.get("unit", "") or "").strip()[:12],
        })
    return cleaned, errors


def spec_fields(template):
    """Fields stored in Product.specs (text and number)."""
    return [f for f in template if f["type"] != "variant"]


def variant_fields(template):
    """Fields stored as Variant rows."""
    return [f for f in template if f["type"] == "variant"]


def parse_number(value):
    """'8' -> 8, '6.5' -> 6.5, '1,000' -> 1000. Raises ValueError if not a number >= 0."""
    number = float(str(value).replace(",", "").strip())
    if number < 0 or number != number:  # negative or NaN
        raise ValueError
    return int(number) if number.is_integer() else number


def validate_specs(template, specs):
    """Check a product's specs against its category template.

    - required fields must be filled in
    - number fields must parse as numbers (stored as numbers, not strings)
    - keys that are not in the template are dropped

    Returns (cleaned_specs, errors) where errors maps field key to a message.
    """
    specs = specs if isinstance(specs, dict) else {}
    cleaned, errors = {}, {}
    for field in spec_fields(template):
        key = field["key"]
        raw = specs.get(key)
        if raw is None or str(raw).strip() == "":
            if field["required"]:
                errors[key] = f"{field['label']} is required."
            continue
        if field["type"] == "number":
            try:
                cleaned[key] = parse_number(raw)
            except ValueError:
                errors[key] = f"{field['label']} must be a number."
        else:
            cleaned[key] = " ".join(str(raw).split())[:TEXT_MAX]
    return cleaned, errors


def validate_variants(template, variants):
    """Check variant options, e.g. [{"key": "colour", "value": "Graphite"}].

    Keys must be variant fields of the template; empty values and duplicates
    are dropped. Returns (cleaned_list, error_message_or_empty).
    """
    allowed = {f["key"] for f in variant_fields(template)}
    cleaned, seen = [], set()
    for item in variants or []:
        if not isinstance(item, dict):
            return [], "Each variant must be an object with key and value."
        key = str(item.get("key", "")).strip()
        value = " ".join(str(item.get("value", "")).split())[:VARIANT_MAX]
        if key not in allowed:
            return [], f"'{key}' is not a variant field of this category."
        if value and (key, value.lower()) not in seen:
            seen.add((key, value.lower()))
            cleaned.append({"key": key, "value": value})
    return cleaned, ""


def labelled_specs(template, specs):
    """Specs in template order with labels and units, for the product page."""
    rows = []
    for field in spec_fields(template):
        if field["key"] in specs:
            rows.append({
                "key": field["key"], "label": field["label"],
                "value": specs[field["key"]], "unit": field.get("unit", ""),
            })
    return rows
