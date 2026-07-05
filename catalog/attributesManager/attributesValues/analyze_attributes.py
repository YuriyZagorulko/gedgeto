"""
analyze_attributes.py

Главный файл Attribute Analyzer

Сканирует все supplier файлы, обновляет attribute_value_mapping.json.
"""

from pathlib import Path

from utils import (
    find_supplier_files,
    normalize_attribute_name,
    ensure_mapping_entry,
    save_json
)

from mapping import MappingManager
from parsers import parse_file
from statistics import Statistics


# ==========================================================
# SETTINGS
# ==========================================================

# Root directories for supplier files
# The analyzer scans these recursively for .xml, .yml, .json files
SCRIPT_DIR = Path(__file__).resolve().parent

SUPPLIERS_ROOTS = [
    SCRIPT_DIR.parent.parent / "suppliers",   # catalog/suppliers
    SCRIPT_DIR.parent.parent / "IT-link",     # catalog/IT-link
    SCRIPT_DIR.parent.parent / "DC-Link",     # catalog/DC-Link
]

SUPPORTED_EXTENSIONS = {
    ".xml",
    ".yml",
    ".json"
}

REPORT_DIR = SCRIPT_DIR / "reports"

REPORT_NEW_VALUES = REPORT_DIR / "new_attribute_values.json"

REPORT_STATISTICS = REPORT_DIR / "attribute_statistics.json"

REPORT_UNKNOWN = REPORT_DIR / "unknown_attributes.json"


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
    files = []
    for root in SUPPLIERS_ROOTS:
        if root.exists():
            files.extend(find_supplier_files(root, SUPPORTED_EXTENSIONS))

    # Deduplicate and sort
    files = sorted(set(files))

    print("Scanning:")
    for f in files:
        print(f"  {f.relative_to(SCRIPT_DIR.parent.parent) if f.is_relative_to(SCRIPT_DIR.parent.parent) else f}")
    print()

    processed_products = set()

    for file in files:

        for row in parse_file(file):

            supplier = row["supplier"]
            sku = row["sku"]
            attribute = row["attribute"]
            value = row["value"]

            #
            # product
            #

            if sku not in processed_products:

                stats.add_product(supplier)

                processed_products.add(sku)

            #
            # attribute remove + mapping
            #

            mapped_attribute = normalize_attribute_name(
                attribute,
                mapping.attribute_remove,
                mapping.attribute_mapping
            )

            if mapped_attribute is None:

                stats.add_removed()

                continue

            if mapped_attribute != attribute:

                stats.add_mapping()

            #
            # value mapping
            #

            value = mapping.map_value(
                mapped_attribute,
                value
            )

            #
            # statistics
            #

            stats.add_attribute(
                supplier,
                mapped_attribute,
                value
            )

            #
            # new values
            #

            if mapping.ensure_value(
                mapped_attribute,
                value
            ):

                stats.add_new_value(
                    mapped_attribute,
                    value
                )

    #
    # save mapping
    #

    mapping.save()

    #
    # save reports
    #

    save_json(
        REPORT_NEW_VALUES,
        stats.export_new_values()
    )

    save_json(
        REPORT_STATISTICS,
        stats.export_attribute_statistics()
    )

    save_json(
        REPORT_UNKNOWN,
        stats.export_unknown_attributes()
    )

    #
    # report
    #

    stats.print_report()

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