import json
import csv
from collections import Counter, defaultdict


# =========================
# CONFIG
# =========================

SUPPLIER_SLUG = "dclink"
SKU_PREFIX = "DCL-"

USD_TO_UAH = 44.3
MARKUP = 1.40

JSON_FILE = "dclink_products.json"
WC_EXPORT_FILE = "../woocommerce_export.csv"
OUTPUT_FILE = "woocommerce_import_dclink_final.csv"

CATEGORIES_FILE = "dclink_categories.json"
CATEGORY_MAPPING_FILE = "../category_mapping.json"
UNKNOWN_CATEGORY_FILE = "unknown_categories_dclink.txt"

DUPLICATE_REPORT = "dclink_duplicate_report.txt"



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
            price * MARKUP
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
            sku_raw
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
# EXPORT
# =========================

with open(
    OUTPUT_FILE,
    "w",
    newline="",
    encoding="utf-8"
) as f:

    writer = csv.writer(f)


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
        "Meta: supplier_sku"

    ])


    for sku, p in final.items():

        hidden = (
            p.get("Visibility") == "hidden"
        )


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
            )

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