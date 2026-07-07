import xml.etree.ElementTree as ET
import csv
import json
import sys
import os


# Add attributesManager to the Python path so imports work from the IT-link directory
_ATTR_MANAGER_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..",
    "attributesManager"
)
if _ATTR_MANAGER_DIR not in sys.path:
    sys.path.insert(0, _ATTR_MANAGER_DIR)

from attribute_processor import (
    process_attribute,
    supplier_name_to_woo_name,
    is_global_woo_name,
    merge_attributes,
)


# =========================
# НАСТРОЙКИ
# =========================

SUPPLIER_SLUG = "itlink"
SKU_PREFIX = "ITL-"

USD_TO_UAH = 1
MARKUP = 1.3

XML_FILE = "itlink.yml"
WC_EXPORT_FILE = "../woocommerce_export.csv"
OUTPUT_FILE = "woocommerce_import_itlink_final.csv"

CATEGORY_FILE = "../category_mapping.json"
UNKNOWN_CATEGORY_FILE = "unknown_categories.txt"
UNKNOWN_ATTRIBUTES_FILE = "unknown_attributes.txt"


# =========================
# УНИВЕРСАЛЬНОЕ ЧТЕНИЕ ПОЛЕЙ
# =========================

def get_field(row, *names):
    for name in names:
        if name in row:
            return row[name] or ""
    return ""


# =========================
# CATEGORY MAPPING
# =========================

with open(
    CATEGORY_FILE,
    "r",
    encoding="utf-8"
) as f:
    CATEGORY_MAP = json.load(f)

unknown_categories = set()


def normalize_category(category):
    if not category:
        return ""

    category = category.strip()

    if category in CATEGORY_MAP:
        return CATEGORY_MAP[category]

    # remember unknown supplier category names for later review
    unknown_categories.add(category)

    # Do NOT return the unknown category name for WooCommerce assignment.
    # Returning empty string will cause the product to be assigned to
    # the global 'Uncategorized' category below.
    return ""


# Track products assigned to the global Uncategorized category
UNCATEGORIZED_LABEL = "Uncategorized"
uncategorized_items = []  # list of (sku, name)


# =========================
# 1. ЧИТАЕМ XML
# =========================

tree = ET.parse(XML_FILE)
root = tree.getroot()

categories_map = {
    cat.attrib["id"]: cat.text
    for cat in root.findall(".//category")
}

new_products = {}

# State for unknown attributes log and dynamic column count
unknown_attributes_log = set()   # set of (supplier_name, woo_name, sku)
max_attr_count = 0

for offer in root.findall(".//offer"):
    supplier_sku = (
        offer.findtext("vendorCode")
        or ""
    ).strip()

    if not supplier_sku:
        continue

    sku = SKU_PREFIX + supplier_sku

    name = offer.findtext(
        "name",
        ""
    )

    vendor = offer.findtext(
        "vendor",
        ""
    )

    picture = offer.findtext(
        "picture",
        ""
    )

    category_id = offer.findtext(
        "categoryId",
        ""
    )

    category_name = categories_map.get(
        category_id,
        ""
    )

    category_name = normalize_category(
        category_name
    )

    description = ""
    raw_attributes = []  # list of (supplier_name, supplier_value)

    for param in offer.findall("param"):
        param_name = (param.attrib.get("name") or "").strip()
        param_value = (param.text or "").strip()
        if param_name == "Опис":
            description = param_value
        elif param_name and param_value:
            raw_attributes.append((param_name, param_value))

    def safe_price(value):
        try:
            return round(
                float(value)
                *
                USD_TO_UAH
                *
                MARKUP
            )
        except:
            return ""

    regular_price = safe_price(
        offer.findtext(
            "price",
            "0"
        )
    )

    rrp = offer.findtext(
        "rrp",
        "0"
    )

    sale_price = (
        safe_price(rrp)
        if rrp != "0"
        else ""
    )

    if sku in new_products:
        print(
            "Duplicate SKU:",
            sku
        )
        continue

    # Process raw attributes through the attribute processor
    processed_attrs = []
    for attr_name, attr_value in raw_attributes:
        result = process_attribute(attr_name, attr_value)
        if result is not None:
            processed_attrs.append(result)
        else:
            # Attribute was skipped — log if it's because mapped name is not global
            woo_candidate = supplier_name_to_woo_name(attr_name)
            if not is_global_woo_name(woo_candidate):
                unknown_attributes_log.add(
                    (attr_name, woo_candidate, sku)
                )

    # Merge duplicate WooCommerce attribute names (combine values with " | ")
    merged_dict = merge_attributes(processed_attrs)
    # Convert to a list of (name, value) tuples
    merged_list = list(merged_dict.items())

    # Track maximum attribute count for dynamic column generation
    if len(merged_list) > max_attr_count:
        max_attr_count = len(merged_list)

    new_products[sku] = {
        "Name": name,
        "Description": description,
        "Regular price": regular_price,
        "Sale price": sale_price,
        "XML Category": category_name,
        "Images": picture,
        "Brand": vendor,
        "In stock?": "1",
        "supplier_sku": supplier_sku,
        "Attributes": merged_list     # deduplicated list of (woo_name, value)
    }


# =========================
# 2. ЧИТАЕМ WOOCOMMERCE
# =========================

final_products = {}

with open(
    WC_EXPORT_FILE,
    newline="",
    encoding="utf-8-sig"
) as f:

    reader = csv.DictReader(f)

    print("\n===== КОЛОНКИ CSV =====")
    print(reader.fieldnames)

    for row in reader:

        sku = get_field(
            row,
            "Артикул",
            "SKU"
        ).strip()

        if not sku:
            continue

        supplier_slug = get_field(
            row,
            "Мета: supplier_slug",
            "Meta: supplier_slug"
        ).strip()

        if supplier_slug and supplier_slug != SUPPLIER_SLUG:
            continue

        existing_categories = get_field(
            row,
            "Категорії",
            "Categories"
        ).strip()

        if sku in new_products:

            new = new_products[sku]

            xml_cat = new["XML Category"]

            # Always use the mapped category from the supplier feed (CATEGORY_MAP).
            # Do not append to existing WooCommerce categories.
            if xml_cat:
                final_category = xml_cat
            else:
                final_category = UNCATEGORIZED_LABEL
                uncategorized_items.append((sku, new.get("Name", "")))

            final_products[sku] = {
                **new,
                "Categories": final_category
            }

        else:

            final_products[sku] = {
                "Name": get_field(
                    row,
                    "Назва",
                    "Name"
                ),
                "Description": get_field(
                    row,
                    "Опис",
                    "Description"
                ),
                "Regular price": get_field(
                    row,
                    "Звичайна ціна",
                    "Regular price"
                ),
                "Sale price": get_field(
                    row,
                    "Ціна зі знижкою",
                    "Sale price"
                ),
                "Categories": existing_categories,
                "Images": get_field(
                    row,
                    "Зображення",
                    "Images"
                ),
                "Brand": get_field(
                    row,
                    "Бренди",
                    "Brand"
                ),
                "In stock?": "0",
                "Visibility": "hidden",
                "supplier_sku": get_field(
                    row,
                    "Мета: supplier_sku",
                    "Meta: supplier_sku"
                )
            }


# =========================
# 3. ДОБАВЛЯЕМ НОВЫЕ
# =========================

for sku, data in new_products.items():

    if sku in final_products:
        continue

    # For new SKUs (not present in WC export), assign mapped category
    xml_cat = data.get("XML Category", "")

    if xml_cat:
        final_cat = xml_cat
    else:
        final_cat = UNCATEGORIZED_LABEL
        uncategorized_items.append((sku, data.get("Name", "")))

    final_products[sku] = {
        **data,
        "Categories": final_cat
    }


# =========================
# 4. ЭКСПОРТ CSV (dynamic columns)
# =========================

with open(
    OUTPUT_FILE,
    "w",
    newline="",
    encoding="utf-8"
) as f:

    writer = csv.writer(f)

    # Build attribute column headers — determine count dynamically
    dynamic_attr_count = max_attr_count
    attr_headers = []
    for i in range(1, dynamic_attr_count + 1):
        attr_headers.extend([
            f"Назва {i} атрибуту",
            f"{i} значення атрибуту",
            f"Атрибут {i} видимий",
            f"Атрибут {i} глобальний"
        ])

    writer.writerow([
        "ID",
        "Type",
        "SKU",
        "Name",
        "Published",
        "Is featured?",
        "Visibility in catalog",
        "Short description",
        "Description",
        "Regular price",
        "Sale price",
        "Categories",
        "Images",
        "Brand",
        "In stock?",
        "Meta: supplier_slug",
        "Meta: supplier_sku",
        *attr_headers
    ])

    for sku, data in final_products.items():

        hidden = (
            data.get("Visibility") == "hidden"
        )

        # Build attribute columns — use merged + deduplicated Attributes list
        attrs = data.get("Attributes") or []
        attr_cols = []
        for i in range(dynamic_attr_count):
            if i < len(attrs):
                woo_name, woo_value = attrs[i]
                attr_cols.extend([woo_name, woo_value, "1", "1"])
            else:
                attr_cols.extend(["", "", "", ""])

        writer.writerow([
            "",
            "simple",
            sku,
            data["Name"],
            "0" if hidden else "1",
            "0",
            "hidden" if hidden else "visible",
            data["Description"],
            data["Description"],
            data["Regular price"],
            data["Sale price"],
            data["Categories"],
            data["Images"],
            data["Brand"],
            data["In stock?"],
            SUPPLIER_SLUG,
            data["supplier_sku"],
            *attr_cols
        ])


# =========================
# 5. НЕИЗВЕСТНЫЕ КАТЕГОРИИ
# =========================

with open(
    UNKNOWN_CATEGORY_FILE,
    "w",
    encoding="utf-8"
) as f:

    for cat in sorted(
        unknown_categories
    ):
        f.write(
            cat + "\n"
        )


# =========================
# 6. НЕИЗВЕСТНЫЕ АТРИБУТЫ
# =========================

with open(
    UNKNOWN_ATTRIBUTES_FILE,
    "w",
    encoding="utf-8"
) as f:

    for supplier_name, woo_name, sku in sorted(
        unknown_attributes_log,
        key=lambda x: (x[1], x[0])
    ):
        f.write(
            f"{supplier_name}\t{woo_name}\t{sku}\n"
        )


print("\n====================")
print("✅ ГОТОВО")
print("====================")
print(
    "Товаров в финальном CSV:",
    len(final_products)
)

print(
    "Новых неизвестных категорий:",
    len(unknown_categories)
)

print(
    "Неизвестных атрибутов (не в woocommerce_global_attributes.csv):",
    len(unknown_attributes_log)
)

# Print Uncategorized items and count
print(
    "Products assigned to Uncategorized:",
    len(uncategorized_items)
)

for sku, name in uncategorized_items:
    print(f"No category: {sku} {name}")