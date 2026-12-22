"""Pure rules in specs.py (no database)."""
from apps.catalog import specs

PHONE = [
    {"key": "brand", "label": "Brand", "type": "text", "required": True, "match_weight": 30, "use_in_compare": True, "unit": ""},
    {"key": "ram", "label": "RAM", "type": "number", "required": True, "match_weight": 15, "use_in_compare": True, "unit": "GB"},
    {"key": "battery", "label": "Battery", "type": "number", "required": False, "match_weight": 5, "use_in_compare": True, "unit": "mAh"},
    {"key": "colour", "label": "Colour", "type": "variant", "required": False, "match_weight": 0, "use_in_compare": False, "unit": ""},
]


def test_valid_template_is_cleaned():
    cleaned, errors = specs.validate_template([
        {"key": "brand", "label": " Brand ", "type": "text", "required": "true", "match_weight": "30"},
    ])
    assert errors == {}
    assert cleaned == [{"key": "brand", "label": "Brand", "type": "text", "required": True,
                        "match_weight": 30, "use_in_compare": False, "unit": ""}]


def test_template_errors():
    _, errors = specs.validate_template([
        {"key": "Brand", "label": "Brand", "type": "text"},           # bad key
        {"key": "ram", "label": "RAM", "type": "decimal"},             # bad type
        {"key": "ram", "label": "RAM", "type": "number"},              # ok
        {"key": "ram", "label": "RAM again", "type": "number"},        # duplicate
        {"key": "colour", "label": "Colour", "type": "variant", "match_weight": 10},  # variant weight
        {"key": "x", "label": "X", "type": "text", "match_weight": 150},              # range
        {"key": "y", "label": "", "type": "text"},                     # label
    ])
    assert set(errors) == {0, 1, 3, 4, 5, 6}


def test_template_must_be_a_list():
    assert specs.validate_template({"key": "x"})[1]


def test_specs_required_number_and_unknown_keys():
    cleaned, errors = specs.validate_specs(PHONE, {"brand": "  Sample  Phone ", "ram": "8", "battery": "1,000", "junk": "x"})
    assert errors == {}
    assert cleaned == {"brand": "Sample Phone", "ram": 8, "battery": 1000}


def test_specs_missing_required_and_bad_number():
    cleaned, errors = specs.validate_specs(PHONE, {"ram": "eight", "battery": ""})
    assert errors == {"brand": "Brand is required.", "ram": "RAM must be a number."}
    assert cleaned == {}


def test_negative_number_rejected_and_decimal_kept():
    assert "ram" in specs.validate_specs(PHONE, {"brand": "a", "ram": "-1"})[1]
    assert specs.validate_specs(PHONE, {"brand": "a", "ram": "6.5"})[0]["ram"] == 6.5


def test_variants():
    cleaned, msg = specs.validate_variants(PHONE, [
        {"key": "colour", "value": "Graphite"}, {"key": "colour", "value": "graphite"}, {"key": "colour", "value": " "},
    ])
    assert msg == "" and cleaned == [{"key": "colour", "value": "Graphite"}]
    assert specs.validate_variants(PHONE, [{"key": "brand", "value": "x"}])[1]


def test_labelled_specs_follow_template_order():
    rows = specs.labelled_specs(PHONE, {"ram": 8, "brand": "Sample"})
    assert [r["label"] for r in rows] == ["Brand", "RAM"]
    assert rows[1]["unit"] == "GB"
