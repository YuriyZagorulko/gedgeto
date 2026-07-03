import json
import csv
from slugify import slugify


# =========================
# CONFIG
# =========================

ATTRIBUTE_MAPPING_FILE = "attributes_final.json"
ATTRIBUTE_REMOVE_FILE = "attribute_remove.json"
ATTRIBUTES_FOUND_FILE = "attributes_found.json"

OUTPUT_FILE = "woocommerce_global_attributes.csv"

# Минимальное количество товаров,
# в которых должен встречаться атрибут
MIN_ATTRIBUTE_USAGE = 100


# =========================
# LOAD ATTRIBUTE MAPPING
# =========================

with open(
    ATTRIBUTE_MAPPING_FILE,
    "r",
    encoding="utf-8"
) as f:

    attribute_mapping = json.load(f)


# =========================
# LOAD ATTRIBUTES TO REMOVE
# =========================

with open(
    ATTRIBUTE_REMOVE_FILE,
    "r",
    encoding="utf-8"
) as f:

    attributes_to_remove = set(json.load(f))


# =========================
# LOAD FOUND ATTRIBUTES
# =========================

with open(
    ATTRIBUTES_FOUND_FILE,
    "r",
    encoding="utf-8"
) as f:

    attributes_found = json.load(f)


# =========================
# MERGE COUNTS AFTER MAPPING
# =========================

final_attribute_counts = {}


for source_attribute, target_attribute in attribute_mapping.items():

    if source_attribute not in attributes_found:
        continue

    # пропускаем удаленные атрибуты
    if (
        source_attribute in attributes_to_remove
        or target_attribute in attributes_to_remove
    ):
        continue

    data = attributes_found[source_attribute]

    # поддержка:
    #
    # "Color": 150
    #
    # или
    #
    # "Color": {
    #     "count":150
    # }

    if isinstance(data, dict):

        count = data.get(
            "count",
            0
        )

    else:

        count = data

    final_attribute_counts[target_attribute] = (
        final_attribute_counts.get(
            target_attribute,
            0
        )
        +
        count
    )


# =========================
# FILTER ATTRIBUTES
# =========================

attributes_to_import = []


for attribute, count in sorted(
    final_attribute_counts.items(),
    key=lambda x: x[1],
    reverse=True
):

    if count >= MIN_ATTRIBUTE_USAGE:

        attributes_to_import.append(
            {
                "name": attribute,
                "slug": slugify(attribute),
                "count": count
            }
        )


# =========================
# REMOVE DUPLICATE NAMES
# =========================

unique_attributes = {}


for attribute in attributes_to_import:

    name = attribute["name"]

    if name not in unique_attributes:

        unique_attributes[name] = attribute


attributes_to_import = list(
    unique_attributes.values()
)


# =========================
# FIX DUPLICATE SLUGS
# =========================

used_slugs = {}


for attribute in attributes_to_import:

    original_slug = attribute["slug"]

    # первый такой slug
    if original_slug not in used_slugs:

        used_slugs[original_slug] = attribute["name"]

        continue

    # пробуем сделать slug из имени
    new_slug = slugify(
        attribute["name"]
    )

    # если он тоже занят
    if new_slug in used_slugs:

        counter = 2

        while f"{new_slug}-{counter}" in used_slugs:

            counter += 1

        new_slug = (
            f"{new_slug}-{counter}"
        )

    attribute["slug"] = new_slug

    used_slugs[new_slug] = attribute["name"]


# =========================
# EXPORT CSV
# =========================

with open(
    OUTPUT_FILE,
    "w",
    newline="",
    encoding="utf-8-sig"
) as f:

    writer = csv.writer(f)

    writer.writerow(
        [
            "Name",
            "Slug",
            "Type",
            "Order by",
            "Has archives"
        ]
    )

    for attribute in attributes_to_import:

        writer.writerow(
            [
                attribute["name"],
                attribute["slug"],
                "select",
                "menu_order",
                "1"
            ]
        )


# =========================
# SUMMARY
# =========================

print()
print("==============================")
print("GLOBAL ATTRIBUTES CREATED")
print("==============================")

print(
    "Source attributes:",
    len(attributes_found)
)

print(
    "Mapped attributes:",
    len(final_attribute_counts)
)

print(
    "Removed attributes:",
    len(attributes_to_remove)
)

print(
    "After filtering:",
    len(attributes_to_import)
)

print(
    "Minimum usage:",
    MIN_ATTRIBUTE_USAGE
)

print(
    "Output file:",
    OUTPUT_FILE
)

print()
print("Imported attributes:")
print("------------------------------")

for item in attributes_to_import:

    print(
        f'{item["name"]:<50}'
        f'{item["slug"]:<50}'
        f'({item["count"]})'
    )
