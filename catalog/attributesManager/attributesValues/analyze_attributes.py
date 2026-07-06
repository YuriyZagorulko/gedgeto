"""
analyze_attributes.py

Главный файл Attribute Analyzer

Сканирует все supplier файлы, обновляет attribute_value_mapping.json.
"""

from pathlib import Path

from utils import (
    find_supplier_files,
    save_json
)

from mapping import MappingManager
from parsers import parse_file, can_parse
from statistics import Statistics

# ==========================================================
# SETTINGS
# ==========================================================

SCRIPT_DIR = Path(__file__).resolve().parent

# Path to attributes_final.json for syncing
ATTRIBUTES_FINAL_FILE = (
    SCRIPT_DIR.parent.parent /
    "attributesManager" /
    "attributes_final.json"
)

SUPPLIERS_ROOTS = [
    SCRIPT_DIR.parent.parent / "suppliers",   # catalog/suppliers
    SCRIPT_DIR.parent.parent / "IT-link",     # catalog/IT-link
    SCRIPT_DIR.parent.parent / "DC-Link",     # catalog/DC-Link
]

SUPPORTED_EXTENSIONS = {".xml", ".yml", ".json"}

REPORT_DIR = SCRIPT_DIR / "reports"

REPORT_NEW_VALUES = REPORT_DIR / "new_attribute_values.json"

REPORT_STATISTICS = REPORT_DIR / "attribute_statistics.json"

REPORT_UNKNOWN = REPORT_DIR / "unknown_attributes.json"

# Максимальная допустимая длина значения атрибута
MAX_VALUE_LENGTH = 150


# ==========================================================
# MAIN
# ==========================================================

def main():

    mapping = MappingManager()
    stats = Statistics()

    print()
    print("=" * 60)
    print("ATTRIBUTE ANALYZER")
    print("=" * 60)
    print()

    # Discover supplier files recursively from all roots
    all_files = []
    for root in SUPPLIERS_ROOTS:
        if root.exists():
            all_files.extend(find_supplier_files(root, SUPPORTED_EXTENSIONS))

    # Deduplicate and sort
    all_files = sorted(set(all_files))

    # Separate product files from non-product files
    product_files = []
    skipped_files = []

    for f in all_files:
        if can_parse(f):
            product_files.append(f)
        else:
            skipped_files.append(f)

    print("Scanning:")
    for f in product_files:
        rel = f.relative_to(SCRIPT_DIR.parent.parent) if f.is_relative_to(SCRIPT_DIR.parent.parent) else f
        print(f"  {rel}")
    print()

    if skipped_files:
        print("Skipped (non-product files):")
        for f in skipped_files:
            rel = f.relative_to(SCRIPT_DIR.parent.parent) if f.is_relative_to(SCRIPT_DIR.parent.parent) else f
            print(f"  {rel}")
        print()

    # Track products per supplier
    processed_products = set()

    # Log длинных значений
    long_values_found = set()

    for file in product_files:

        for row in parse_file(file):

            supplier = row["supplier"]
            sku = row["sku"]
            attribute = row["attribute"]
            value = row["value"]

            #
            # product
            #

            product_key = row.get("product_idx")
            if product_key is not None:
                product_key = f"{file.name}:{product_key}"
            else:
                product_key = f"{file.name}:{sku}"

            if product_key not in processed_products:
                stats.add_product(supplier)
                processed_products.add(product_key)

            #
            # attribute remove + mapping + is_allowed
            #

            mapped_attribute = mapping.map_attribute(attribute)

            if mapped_attribute is None:
                stats.add_removed()
                continue

            if mapped_attribute != attribute:
                stats.add_mapping()

            #
            # value mapping
            #

            value = mapping.map_value(mapped_attribute, value)

            #
            # statistics
            #

            stats.add_attribute(supplier, mapped_attribute, value)

            #
            # long value detection (before filtering)
            #

            if len(value) > MAX_VALUE_LENGTH:
                long_key = (supplier, mapped_attribute)
                if long_key not in long_values_found:
                    long_values_found.add(long_key)
                    print(f"  [LONG VALUE] {supplier} | {mapped_attribute}")
                    print(f"    {value[:300]}...")
                    print()

            #
            # new values
            #

            if mapping.ensure_value(mapped_attribute, value):
                stats.add_new_value(mapped_attribute, value)

    #
    # deduplicate attributes
    #

    dedup_report = mapping.deduplicate_attributes()

    if dedup_report["merged"] or dedup_report["removed"]:
        print()
        print("=" * 60)
        print("DEDUPLICATION")
        print("=" * 60)
        for item in dedup_report["merged"]:
            print(f"  Merged: {item['from']} -> {item['to']} ({item['values_merged']} values)")
        for key in dedup_report["removed"]:
            print(f"  Removed empty: {key}")

    #
    # save mapping
    #

    mapping.save()

    #
    # save reports
    #

    save_json(REPORT_NEW_VALUES, stats.export_new_values())
    save_json(REPORT_STATISTICS, stats.export_attribute_statistics())
    save_json(REPORT_UNKNOWN, stats.export_unknown_attributes())

    #
    # report
    #

    stats.print_report()

    if long_values_found:
        print()
        print("=" * 60)
        print(f"LONG VALUES FOUND ({len(long_values_found)} unique)")
        print("=" * 60)
        for supplier, attr in sorted(long_values_found):
            print(f"  {supplier:15} | {attr}")

    print()
    print("attribute_value_mapping.json updated.")
    print()
    print("=" * 60)
    print("DONE")
    print("=" * 60)
    print()


# ==========================================================
# ENTRY
# ==========================================================

if __name__ == "__main__":
    main()