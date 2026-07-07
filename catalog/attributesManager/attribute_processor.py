"""
Shared attribute processing module.

Processing order:
1. Receive supplier attribute name and value from the caller.
2. Skip if supplier name exists in attribute_remove.json.
3. Map supplier name using attributes_final.json.
4. Verify the mapped name exists in woocommerce_global_attributes.csv.
5. If value mapping exists in attribute_value_mapping_final.json:
   - Look up the supplier value → use mapped WooCommerce value if found, skip if not found.
   - If no value mapping dictionary exists for this attribute: keep original value.
6. Return (woocommerce_name, final_value) or None if the attribute should be skipped.
"""

import csv
import json
import os

# Paths relative to the attributesManager directory
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))

_REMOVE_PATH = os.path.join(_BASE_DIR, "attribute_remove.json")
_FINAL_MAP_PATH = os.path.join(_BASE_DIR, "attributes_final.json")
_GLOBAL_ATTR_PATH = os.path.join(_BASE_DIR, "woocommerce_global_attributes.csv")
_VALUE_MAP_PATH = os.path.join(_BASE_DIR, "config", "attribute_value_mapping_final.json")


# ── Cached data ──────────────────────────────────────────────────────────────

_remove = None
_final_map = None
_global_names = None
_value_map = None


def _load_remove():
    global _remove
    if _remove is None:
        try:
            with open(_REMOVE_PATH, "r", encoding="utf-8") as f:
                _remove = set(json.load(f).keys())
        except FileNotFoundError:
            _remove = set()
    return _remove


def _load_final_map():
    global _final_map
    if _final_map is None:
        try:
            with open(_FINAL_MAP_PATH, "r", encoding="utf-8") as f:
                _final_map = json.load(f)
        except FileNotFoundError:
            _final_map = {}
    return _final_map


def _load_global_names():
    global _global_names
    if _global_names is None:
        _global_names = set()
        try:
            with open(_GLOBAL_ATTR_PATH, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    name = row.get("Name", "").strip()
                    if name:
                        _global_names.add(name)
        except FileNotFoundError:
            pass
    return _global_names


def _load_value_map():
    global _value_map
    if _value_map is None:
        try:
            with open(_VALUE_MAP_PATH, "r", encoding="utf-8") as f:
                _value_map = json.load(f)
        except FileNotFoundError:
            _value_map = {}
    return _value_map


# ── Public API ───────────────────────────────────────────────────────────────


def supplier_name_to_woo_name(supplier_name: str):
    """
    Map a supplier attribute name to its WooCommerce name using attributes_final.json.

    Returns the mapped name, or the original name if not found in the final map.
    Does NOT validate against global attributes.
    """
    mapped = _load_final_map().get(supplier_name.strip())
    return mapped if mapped is not None else supplier_name.strip()


def is_global_woo_name(woo_name: str) -> bool:
    """Check if a WooCommerce attribute name exists in the global attributes CSV."""
    return woo_name.strip() in _load_global_names()


def process_attribute(supplier_name: str, supplier_value: str):
    """
    Process one supplier attribute through the full pipeline.

    Args:
        supplier_name:  Original attribute name from the supplier feed.
        supplier_value: Original attribute value from the supplier feed.

    Returns:
        (woocommerce_attr_name, final_value) if the attribute passes all checks,
        or None if it should be skipped.
    """
    supplier_name = supplier_name.strip()
    supplier_value = str(supplier_value).strip()

    if not supplier_name or not supplier_value:
        return None

    # ── 2. Remove check ──────────────────────────────────────────────────
    if supplier_name in _load_remove():
        return None

    # ── 3. Map name ──────────────────────────────────────────────────────
    mapped_name = _load_final_map().get(supplier_name)
    if mapped_name is None:
        # Not in final map → keep the original name
        mapped_name = supplier_name

    # ── 4. Validate against global attributes ────────────────────────────
    if mapped_name not in _load_global_names():
        return None

    # ── 5. Value mapping ─────────────────────────────────────────────────
    attr_value_map = _load_value_map().get(mapped_name)

    if attr_value_map is not None:
        # A value-mapping dictionary exists for this attribute
        if supplier_value in attr_value_map:
            final_value = attr_value_map[supplier_value]
        else:
            # Supplier value not in the mapping → skip the whole attribute
            return None
    else:
        # No value-mapping → keep the original supplier value
        final_value = supplier_value

    return (mapped_name, final_value)


def merge_attributes(attr_list):
    """
    Merge a list of (woo_name, value) tuples into a dict of
    {woo_name: sorted_unique_values_string}.

    Duplicate attribute names are merged by combining all unique values
    separated by ' | ' (the standard WooCommerce CSV value separator).
    """
    merged = {}
    for woo_name, value in attr_list:
        if woo_name in merged:
            merged[woo_name].add(value)
        else:
            merged[woo_name] = {value}
    # Sort values for deterministic output
    return {
        name: " | ".join(sorted(values))
        for name, values in merged.items()
    }


def reset_cache():
    """Reset all caches (useful for testing)."""
    global _remove, _final_map, _global_names, _value_map
    _remove = None
    _final_map = None
    _global_names = None
    _value_map = None
