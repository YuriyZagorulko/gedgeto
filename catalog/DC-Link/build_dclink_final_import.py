import json
import csv
import sys
import os
from collections import Counter, defaultdict


# =========================
# CONFIG
# =========================

SUPPLIER_SLUG = "dclink"
SKU_PREFIX = "DCL-"

USD_TO_UAH = 44.3

# Tiered markup rules: (price_threshold, multiplier)
# Evaluated from lowest threshold to highest.
# The first matching rule (price <= threshold) is applied.
# The last rule with float("inf") catches any higher price.
MARKUP_RULES = [
    (200, 1.50),          # up to 200 UAH → +50%
    (500, 1.45),          # up to 500 UAH → +45%
    (1000, 1.40),         # up to 1000 UAH → +40%
    (3000, 1.35),         # up to 3000 UAH → +35%
    (7000, 1.30),         # up to 7000 UAH → +30%
    (15000, 1.25),        # up to 15000 UAH → +25%
    (float("inf"), 1.20), # above 15000 UAH → +20%
]

JSON_FILE = "dclink_products.json"
WC_EXPORT_FILE = "../woocommerce_export.csv"
OUTPUT_FILE = "woocommerce_import_dclink_final.csv"

CATEGORIES_FILE = "dclink_categories.json"
CATEGORY_MAPPING_FILE = "../final data mapping/category_mapping.json"
UNKNOWN_CATEGORY_FILE = "unknown_categories_dclink.txt"
UNKNOWN_ATTRIBUTES_FILE = "unknown_attributes_dclink.txt"
UNKNOWN_ATTRIBUTE_VALUES_FILE = "unknown_attribute_values_dclink.txt"

DUPLICATE_REPORT = "dclink_duplicate_report.txt"

# Paths to attribute JSON files in the "final data mapping" directory
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_FINAL_MAPPING_DIR = os.path.join(_SCRIPT_DIR, "..", "final data mapping")

_ATTR_REMOVE_PATH = os.path.join(_FINAL_MAPPING_DIR, "attribute_remove.json")
_ATTR_FINAL_MAP_PATH = os.path.join(_FINAL_MAPPING_DIR, "attributes_final.json")
_ATTR_VALUE_REMOVE_PATH = os.path.join(_FINAL_MAPPING_DIR, "attribute_value_to_remove.json")
_ATTR_VALUE_MAP_PATH = os.path.join(_FINAL_MAPPING_DIR, "attribute_value_mapping_final.json")


# ── Cached attribute data (loaded on demand) ────────────────────────────────

_attr_remove = None
_attr_final_map = None
_attr_value_remove = None
_attr_value_map = None


def _load_attr_remove():
    """Load attribute_remove.json → set of supplier attribute names to remove."""
    global _attr_remove
    if _attr_remove is None:
        try:
            with open(_ATTR_REMOVE_PATH, "r", encoding="utf-8") as f:
                _attr_remove = set(json.load(f).keys())
        except FileNotFoundError:
            _attr_remove = set()
    return _attr_remove


def _load_attr_final_map():
    """Load attributes_final.json → {supplier_name: woo_name}."""
    global _attr_final_map
    if _attr_final_map is None:
        try:
            with open(_ATTR_FINAL_MAP_PATH, "r", encoding="utf-8") as f:
                _attr_final_map = json.load(f)
        except FileNotFoundError:
            _attr_final_map = {}
    return _attr_final_map


def _load_attr_value_remove():
    """
    Load attribute_value_to_remove.json → {woo_name: {value_to_remove, ...}}.
    Format: {"AttributeName": ["value1", "value2", ...]}
    """
    global _attr_value_remove
    if _attr_value_remove is None:
        try:
            with open(_ATTR_VALUE_REMOVE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                _attr_value_remove = {
                    k: set(v) if isinstance(v, list) else set()
                    for k, v in data.items()
                }
        except FileNotFoundError:
            _attr_value_remove = {}
    return _attr_value_remove


def _load_attr_value_map():
    """Load attribute_value_mapping_final.json → {woo_name: {supplier_val: woo_val}}."""
    global _attr_value_map
    if _attr_value_map is None:
        try:
            with open(_ATTR_VALUE_MAP_PATH, "r", encoding="utf-8") as f:
                _attr_value_map = json.load(f)
        except FileNotFoundError:
            _attr_value_map = {}
    return _attr_value_map


# ── Sentinels for process_attribute return values ──────────────────────────

_ATTR_SKIP = object()          # silently skip (removed or value removed)
_ATTR_UNKNOWN_NAME = object()  # attribute name not mapped → log + skip
_ATTR_UNKNOWN_VALUE = object() # value not in mapping table → log and skip


def process_attribute(supplier_name, supplier_value):
    """
    Process one supplier attribute through the full pipeline.

    Processing order:
      1. Remove unwanted attributes  (attribute_remove.json)
      2. Map attribute name           (attributes_final.json)
      3. Remove unwanted values       (attribute_value_to_remove.json)
      4. Map attribute values         (attribute_value_mapping_final.json)
      5. Report unknown values

    Returns one of:
      (woo_name, final_value)       → success
      _ATTR_SKIP                    → skip silently
      (_ATTR_UNKNOWN_NAME, name)    → name not in final map
      (_ATTR_UNKNOWN_VALUE, woo_name, value) → value not in value-mapping table
    """
    supplier_name = supplier_name.strip()
    supplier_value = str(supplier_value).strip()

    if not supplier_name or not supplier_value:
        return _ATTR_SKIP

    # ── Step 1 — Remove unwanted attributes ──────────────────────────────
    if supplier_name in _load_attr_remove():
        return _ATTR_SKIP

    # ── Step 2 — Map attribute name ──────────────────────────────────────
    mapped_name = _load_attr_final_map().get(supplier_name)
    if mapped_name is None:
        # No mapping exists → will be logged by the caller
        return (_ATTR_UNKNOWN_NAME, supplier_name)

    # ── Step 3 — Remove unwanted values ──────────────────────────────────
    value_remove_map = _load_attr_value_remove()
    if mapped_name in value_remove_map and supplier_value in value_remove_map[mapped_name]:
        return _ATTR_SKIP

    # ── Step 4 — Map attribute values ────────────────────────────────────
    attr_value_map = _load_attr_value_map().get(mapped_name)

    if attr_value_map is not None:
        # A value-mapping dictionary exists for this attribute
        if supplier_value in attr_value_map:
            final_value = attr_value_map[supplier_value]
        else:
            # ── Step 5 — Unknown value ───────────────────────────────────
            # Return a marker so the caller logs this and skips the value
            return (_ATTR_UNKNOWN_VALUE, mapped_name, supplier_value)
    else:
        # No value-mapping → all values are unknown for this attribute
        return (_ATTR_UNKNOWN_VALUE, mapped_name, supplier_value)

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


# =========================
# HELPERS
# =========================

def get_field(row, *names):

    for name in names:
        if name in row:
            return row[name] or ""

    return ""



# =========================
# LOAD CATEGORIES
# =========================

def load_categories():

    with open(
        CATEGORIES_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        data = json.load(f)

    return {
        str(c["categoryID"]).strip():
            c["name"].strip()
        for c in data
    }



# =========================
# PRICE
# =========================

def get_markup(price_uah):
    """
    Return the markup multiplier for a given price in UAH
    according to MARKUP_RULES.

    Rules are evaluated from lowest threshold to highest;
    the first rule where price_uah <= threshold wins.
    The last rule (threshold = inf) always matches.
    """
    for threshold, multiplier in MARKUP_RULES:
        if price_uah <= threshold:
            return multiplier
    return MARKUP_RULES[-1][1]  # fallback (should never reach here)


def pick_price(item):

    try:

        price_uah = item.get("price_uah")

        if price_uah not in (None, "", 0):

            price = float(price_uah)

        else:

            usd_price = float(
                item.get(
                    "price",
                    0
                )
            )

            if usd_price <= 0:
                return ""

            price = usd_price * USD_TO_UAH


        if price <= 0:
            return ""


        return round(
            price * get_markup(price)
        )


    except:

        return ""



# =========================
# LOAD JSON
# =========================

with open(
    JSON_FILE,
    "r",
    encoding="utf-8"
) as f:

    feed = json.load(f)


print(
    f"Всего товаров в JSON: {len(feed)}"
)



# =========================
# DIAGNOSTICS
# =========================

vendor_counts = Counter(
    item.get("vendorID")
    for item in feed
)


print("\nТОП vendorID:")

for vid, cnt in vendor_counts.most_common(20):

    print(
        f"{vid}: {cnt}"
    )



# =========================
# CATEGORY MAPPING
# =========================

with open(
    CATEGORY_MAPPING_FILE,
    "r",
    encoding="utf-8"
) as f:

    CATEGORY_MAP = json.load(f)


unknown_categories = set()


UNCATEGORIZED_LABEL = "Uncategorized"
uncategorized_items = []  # list of (sku, name)


def normalize_category(category):

    category = str(
        category or ""
    ).strip()


    if not category:
        return ""


    if category in CATEGORY_MAP:
        return CATEGORY_MAP[category]


    unknown_categories.add(category)

    return ""



dc_map = load_categories()



# =========================
# BUILD PRODUCTS
# =========================

new_products = {}

duplicate_skus = 0
duplicate_list = defaultdict(list)
empty_sku = 0

# State for unknown attributes / values log and dynamic column count
unknown_attributes_log = set()          # set of (supplier_name, woo_name, sku)
unknown_attribute_values_log = set()    # set of (woo_name, supplier_value, sku)
max_attr_count = 0

# =========================
# BUILD PRODUCTS
# =========================

for item in feed:

    sku_raw = str(
        item.get(
            "articul",
            ""
        )
    ).strip()


    if not sku_raw:

        empty_sku += 1

        continue


    sku = SKU_PREFIX + sku_raw


    if sku in new_products:

        duplicate_skus += 1


        duplicate_list[sku].append({

            "name": item.get(
                "name",
                ""
            ),

            "id": item.get(
                "id",
                ""
            ),

            "categoryID": item.get(
                "categoryID",
                ""
            ),

            "vendorID": item.get(
                "vendorID",
                ""
            ),

            "price": item.get(
                "price",
                ""
            )

        })

        continue



    category_id = str(
        item.get(
            "categoryID",
            ""
        )
    ).strip()


    category = normalize_category(
        dc_map.get(
            category_id,
            ""
        )
    )


    # Process raw attributes through the internal attribute processor
    raw_options = item.get("options") or []
    processed_attrs = []
    for opt in raw_options:
        opt_name = (opt.get("OptionName") or "").strip()
        opt_value = (opt.get("ValueName") or "").strip()
        if opt_name and opt_value:
            result = process_attribute(opt_name, opt_value)
            if result is _ATTR_SKIP:
                # Silently skip (removed attribute / removed value)
                pass
            elif isinstance(result, tuple) and result and result[0] is _ATTR_UNKNOWN_NAME:
                # Attribute name not in final mapping → log and skip
                unknown_attributes_log.add(
                    (result[1], result[1], sku)
                )
            elif isinstance(result, tuple) and result and result[0] is _ATTR_UNKNOWN_VALUE:
                # Value not in value-mapping table → log and skip (do NOT export)
                woo_name, original_value = result[1], result[2]
                unknown_attribute_values_log.add(
                    (woo_name, original_value, sku)
                )
                # Do NOT append — the value is excluded from export
            else:
                # Normal successful result
                processed_attrs.append(result)

    # Merge duplicate WooCommerce attribute names (combine values with " | ")
    merged_dict = merge_attributes(processed_attrs)
    merged_list = list(merged_dict.items())

    # Track maximum attribute count for dynamic column generation
    if len(merged_list) > max_attr_count:
        max_attr_count = len(merged_list)

    new_products[sku] = {

        "Name":
            item.get(
                "name",
                ""
            ),

        "Description":
            item.get(
                "brief_description",
                ""
            ),

        "Regular price":
            pick_price(item),

        "Sale price":
            "",

        "Categories":
            category,

        "Images":
            item.get(
                "full_image",
                ""
            ),

        "Brand":
            "",

        "In stock?":
            "1",

        "supplier_sku":
            sku_raw,

        "Attributes":
            merged_list     # deduplicated list of (woo_name, value)
    }



print(
    f"\nТоваров после обработки: {len(new_products)}"
)

print(
    f"Пустых SKU: {empty_sku}"
)

print(
    f"Дубликатов SKU: {duplicate_skus}"
)



# =========================
# DUPLICATE REPORT
# =========================

if duplicate_list:

    with open(
        DUPLICATE_REPORT,
        "w",
        encoding="utf-8"
    ) as f:

        f.write(
            "DCLINK DUPLICATE SKU REPORT\n"
        )

        f.write(
            "=" * 50 + "\n\n"
        )


        for sku, items in duplicate_list.items():

            f.write(
                f"SKU: {sku}\n\n"
            )


            f.write(
                "Оригинал:\n"
            )

            f.write(
                "  "
                +
                new_products[sku]["Name"]
                +
                "\n\n"
            )


            f.write(
                "Дубликаты:\n"
            )


            for d in items:

                f.write(
                    f"  Название: {d['name']}\n"
                    f"  ID: {d['id']}\n"
                    f"  categoryID: {d['categoryID']}\n"
                    f"  vendorID: {d['vendorID']}\n"
                    f"  price: {d['price']}\n\n"
                )


    print(
        f"\n⚠️ Отчет дубликатов создан: {DUPLICATE_REPORT}"
    )


else:

    print(
        "\nДубликатов DCLINK не найдено"
    )

    # =========================
# LOAD CURRENT WC EXPORT
# =========================

final = {}

wc_skus = Counter()
wc_duplicate_rows = defaultdict(list)


try:

    with open(
        WC_EXPORT_FILE,
        newline="",
        encoding="utf-8-sig"
    ) as f:

        reader = csv.DictReader(f)


        print(
            "\n===== КОЛОНКИ CSV ====="
        )

        print(
            reader.fieldnames
        )


        for row in reader:


            sku = get_field(
                row,
                "Артикул",
                "SKU"
            ).strip()


            if not sku:
                continue



            wc_skus[sku] += 1


            if wc_skus[sku] > 1:

                wc_duplicate_rows[sku].append(row)



            supplier = get_field(
                row,
                "Мета: supplier_slug",
                "Meta: supplier_slug"
            ).strip()



            if supplier and supplier != SUPPLIER_SLUG:

                continue



            existing_categories = get_field(
                row,
                "Категорії",
                "Categories"
            ).strip()



            # =====================
            # UPDATE EXISTING
            # =====================

            if sku in new_products:

                new_category = new_products[sku][
                    "Categories"
                ]

                if new_category:
                    final_category = new_category
                else:
                    final_category = UNCATEGORIZED_LABEL
                    uncategorized_items.append((sku, new_products[sku].get("Name", "")))

                final[sku] = {

                    **new_products[sku],

                    "Categories":
                        final_category,

                    "Visibility":
                        "visible"

                }



            # =====================
            # HIDE OLD PRODUCTS
            # =====================

            else:


                final[sku] = {

                    "Name":
                        get_field(
                            row,
                            "Назва",
                            "Name"
                        ),

                    "Description":
                        get_field(
                            row,
                            "Опис",
                            "Description"
                        ),

                    "Regular price":
                        get_field(
                            row,
                            "Звичайна ціна",
                            "Regular price"
                        ),

                    "Sale price":
                        get_field(
                            row,
                            "Ціна зі знижкою",
                            "Sale price"
                        ),

                    "Categories":
                        existing_categories,

                    "Images":
                        get_field(
                            row,
                            "Зображення",
                            "Images"
                        ),

                    "Brand":
                        get_field(
                            row,
                            "Бренди",
                            "Brand"
                        ),

                    "In stock?":
                        "0",

                    "Visibility":
                        "hidden",

                    "supplier_sku":
                        get_field(
                            row,
                            "Мета: supplier_sku",
                            "Meta: supplier_sku"
                        )

                }


except FileNotFoundError:

    print(
        "woocommerce_export.csv не найден."
    )

    print(
        "Будет создан новый импортный файл."
    )



# =========================
# SHOW WC DUPLICATES
# =========================

print(
    "\n===== ДУБЛИКАТЫ В WOOCOMMERCE ====="
)


found_wc_duplicates = False


for sku, count in wc_skus.items():

    if count > 1:

        found_wc_duplicates = True

        print(
            f"{sku} - {count} шт."
        )


if not found_wc_duplicates:

    print(
        "Дубликатов SKU в WooCommerce нет"
    )
    
    # =========================
# ADD NEW PRODUCTS
# =========================

added = 0


for sku, data in new_products.items():

    if sku not in final:

        category = data.get("Categories", "")

        if category:
            final_category = category
        else:
            final_category = UNCATEGORIZED_LABEL
            uncategorized_items.append((sku, data.get("Name", "")))

        final[sku] = {

            **data,

            "Categories": final_category,

            "Visibility":
                "visible"

        }

        added += 1



print(
    f"\nНовых товаров добавлено: {added}"
)



# =========================
# EXPORT (dynamic columns)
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


    for sku, p in final.items():

        hidden = (
            p.get("Visibility") == "hidden"
        )

        # Build attribute columns — use merged + deduplicated Attributes list
        attrs = p.get("Attributes") or []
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

            p["Name"],

            0 if hidden else 1,

            0,

            p.get(
                "Visibility",
                "visible"
            ),

            p["Description"],

            p["Description"],

            p["Regular price"],

            p["Sale price"],

            p["Categories"],

            p["Images"],

            p["Brand"],

            p["In stock?"],

            SUPPLIER_SLUG,

            p.get(
                "supplier_sku",
                ""
            ),

            *attr_cols

        ])




# =========================
# UNKNOWN CATEGORIES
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
# UNKNOWN ATTRIBUTES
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



# =========================
# UNKNOWN ATTRIBUTE VALUES
# =========================

with open(
    UNKNOWN_ATTRIBUTE_VALUES_FILE,
    "w",
    encoding="utf-8"
) as f:

    for woo_name, supplier_value, sku in sorted(
        unknown_attribute_values_log,
        key=lambda x: (x[0], x[1])
    ):
        f.write(
            f"{woo_name}\t{supplier_value}\t{sku}\n"
        )



# =========================
# FINISH
# =========================

print(
    "\n===================="
)

print(
    "✅ ГОТОВО"
)

print(
    "===================="
)


print(
    f"Экспортировано товаров: {len(final)}"
)

print(
    f"Новых товаров: {added}"
)

print(
    f"Неизвестных категорий: {len(unknown_categories)}"
)

print(
    f"Неизвестных атрибутов (нет в attributes_final.json):",
    len(unknown_attributes_log)
)

print(
    f"Неизвестных значений атрибутов (нет в attribute_value_mapping_final.json):",
    len(unknown_attribute_values_log)
)

print(
    f"Продуктов в Uncategorized: {len(uncategorized_items)}"
)

for sku, name in uncategorized_items:
    print(f"No category: {sku} {name}")

print(
    f"Файл: {OUTPUT_FILE}"
)

print(
    f"Файл неизвестных категорий: {UNKNOWN_CATEGORY_FILE}"
)

print(
    f"Файл неизвестных атрибутов: {UNKNOWN_ATTRIBUTES_FILE}"
)

print(
    f"Файл неизвестных значений атрибутов: {UNKNOWN_ATTRIBUTE_VALUES_FILE}"
)