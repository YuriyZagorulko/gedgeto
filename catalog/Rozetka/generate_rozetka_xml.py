#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
==========================================================
Rozetka XML Generator for WooCommerce
Version: 1.0
==========================================================

Автор: ChatGPT

Назначение:
    Конвертация экспорта WooCommerce CSV
    в XML для загрузки на Rozetka.

==========================================================
"""

import csv
import json
import logging
import os
import shutil
from pathlib import Path
from datetime import datetime
import xml.etree.ElementTree as ET

# ==========================================================
# Загрузка конфигурации
# ==========================================================

CONFIG_FILE = "config.json"

DEFAULT_CONFIG = {

    "shop_name": "My Shop",
    "company": "My Company",
    "site_url": "https://example.com",

    "input_file": "wordpress_export.csv",
    "output_file": "rozetka.xml",

    "currency": "UAH",

    "export_only_published": True,
    "export_only_in_stock": False,

    "default_stock": 100,

    "use_sale_price": True,

    "max_images": 15,

    "create_log": True,
    "create_errors_file": True,

    "backup_old_xml": True

}


def load_config():

    if not os.path.exists(CONFIG_FILE):

        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(
                DEFAULT_CONFIG,
                f,
                ensure_ascii=False,
                indent=4
            )

        print(
            "Создан config.json.\n"
            "Заполните его и запустите программу снова."
        )

        exit()

    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


config = load_config()

# ==========================================================
# LOG
# ==========================================================

if config.get("create_log", True):

    logging.basicConfig(
        filename="log.txt",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8"
    )

else:

    logging.basicConfig(
        level=logging.CRITICAL
    )

logging.info("======================================")
logging.info("START EXPORT")
logging.info("======================================")

# ==========================================================
# BACKUP
# ==========================================================

if config.get("backup_old_xml", True):

    if os.path.exists(config["output_file"]):

        backup_name = (
            Path(config["output_file"]).stem
            + "_backup_"
            + datetime.now().strftime("%Y%m%d_%H%M%S")
            + ".xml"
        )

        shutil.copy(
            config["output_file"],
            backup_name
        )

        logging.info(
            f"Backup created: {backup_name}"
        )

# ==========================================================
# Statistics
# ==========================================================

stats = {

    "total": 0,
    "exported": 0,
    "skipped": 0,
    "errors": 0,
    "no_price": 0,
    "no_image": 0,
    "duplicate_sku": 0

}

# ==========================================================
# Errors list
# ==========================================================

errors = []

# ==========================================================
# SKU cache
# ==========================================================

sku_cache = set()

# ==========================================================
# XML
# ==========================================================

catalog = ET.Element(
    "yml_catalog",
    date=datetime.now().strftime("%Y-%m-%d %H:%M")
)

shop = ET.SubElement(catalog, "shop")

ET.SubElement(
    shop,
    "name"
).text = config["shop_name"]

ET.SubElement(
    shop,
    "company"
).text = config["company"]

ET.SubElement(
    shop,
    "url"
).text = config["site_url"]

# ==========================================================
# Currency
# ==========================================================

currencies = ET.SubElement(
    shop,
    "currencies"
)

ET.SubElement(
    currencies,
    "currency",
    id=config["currency"],
    rate="1"
)

# ==========================================================
# Categories
# ==========================================================

categories_xml = ET.SubElement(
    shop,
    "categories"
)

category_map = {}
category_counter = 1

# ==========================================================
# Offers
# ==========================================================

offers = ET.SubElement(
    shop,
    "offers"
)

# ==========================================================
# CSV
# ==========================================================

INPUT = config["input_file"]

if not os.path.exists(INPUT):

    print(f"Файл {INPUT} не найден.")
    exit()

logging.info(f"Reading {INPUT}")

with open(
    INPUT,
    "r",
    encoding="utf-8-sig",
    newline=""
) as csvfile:

    reader = csv.DictReader(csvfile)

    for row in reader:

        stats["total"] += 1

        # дальнейшая обработка будет ниже

        # ======================================================
        # SKU
        # ======================================================

        sku = (
            row.get("Артикул", "")
            or row.get("SKU", "")
            or row.get("Артикул (SKU)", "")
        ).strip()

        if sku == "":
            sku = f"ID_{stats['total']}"

        # ======================================================
        # Проверка дублей SKU
        # ======================================================

        if sku in sku_cache:

            stats["duplicate_sku"] += 1
            stats["errors"] += 1

            errors.append({
                "sku": sku,
                "error": "Duplicate SKU"
            })

            logging.warning(
                f"Duplicate SKU: {sku}"
            )

            continue

        sku_cache.add(sku)

        # ======================================================
        # Published
        # ======================================================

        if config["export_only_published"]:

            published = (
                row.get("Опубліковано", "")
                or row.get("Published", "")
            ).strip()

            if str(published).lower() not in [
                "1",
                "yes",
                "true",
                "publish",
                "published"
            ]:

                stats["skipped"] += 1
                continue

        # ======================================================
        # Name
        # ======================================================

        name = (
            row.get("Назва", "")
            or row.get("Name", "")
        ).strip()

        if name == "":

            stats["errors"] += 1

            errors.append({
                "sku": sku,
                "error": "Empty name"
            })

            continue

        # ======================================================
        # Price
        # ======================================================

        regular_price = (
            row.get("Звичайна ціна", "")
            or row.get("Regular price", "")
        ).strip()

        sale_price = (
            row.get("Ціна зі знижкою", "")
            or row.get("Sale price", "")
        ).strip()

        price = regular_price

        if config["use_sale_price"]:

            if sale_price != "":
                price = sale_price

        price = price.replace(" ", "")
        price = price.replace(",", ".")

        if price == "":

            stats["no_price"] += 1
            stats["errors"] += 1

            errors.append({
                "sku": sku,
                "error": "No price"
            })

            logging.warning(
                f"No price: {sku}"
            )

            continue

        # ======================================================
        # Category
        # ======================================================

        category = (
            row.get("Категорії", "")
            or row.get("Categories", "")
        ).strip()

        if category == "":
            category = "Без категорії"

        if category not in category_map:

            category_map[category] = str(
                category_counter
            )

            ET.SubElement(

                categories_xml,
                "category",
                id=str(category_counter)

            ).text = category

            category_counter += 1

        category_id = category_map[category]

        # ======================================================
        # Brand
        # ======================================================

        brand = (
            row.get("Бренди", "")
            or row.get("Brand", "")
        ).strip()

        # ======================================================
        # Description
        # ======================================================

        description = (
            row.get("Опис", "")
            or row.get("Description", "")
        ).strip()

        if description == "":

            description = (
                row.get(
                    "Короткий опис",
                    ""
                )
                or row.get(
                    "Short description",
                    ""
                )
            ).strip()

        # ======================================================
        # Images
        # ======================================================

        image_string = (
            row.get("Зображення", "")
            or row.get("Images", "")
        ).strip()

        image_list = []

        if image_string != "":

            for img in image_string.split(","):

                img = img.strip()

                if img != "":
                    image_list.append(img)

        else:

            stats["no_image"] += 1

            logging.warning(
                f"No image: {sku}"
            )

        # ======================================================
        # Создание OFFER
        # ======================================================

        offer = ET.SubElement(
            offers,
            "offer",
            {
                "id": sku,
                "available": "true"
            }
        )

        # ======================================================
        # PRICE
        # ======================================================

        ET.SubElement(
            offer,
            "price"
        ).text = str(price)

        # ======================================================
        # CURRENCY
        # ======================================================

        ET.SubElement(
            offer,
            "currencyId"
        ).text = config["currency"]

        # ======================================================
        # CATEGORY
        # ======================================================

        ET.SubElement(
            offer,
            "categoryId"
        ).text = str(category_id)

        # ======================================================
        # BRAND
        # ======================================================

        if brand:

            ET.SubElement(
                offer,
                "vendor"
            ).text = brand

        # ======================================================
        # ARTICLE
        # ======================================================

        ET.SubElement(
            offer,
            "article"
        ).text = sku

        # ======================================================
        # STOCK
        # ======================================================

        stock = row.get(
            "Кількість на складі",
            ""
        ).strip()

        if stock == "":

            stock = str(
                config["default_stock"]
            )

        ET.SubElement(
            offer,
            "stock_quantity"
        ).text = stock

        # ======================================================
        # NAME
        # ======================================================

        ET.SubElement(
            offer,
            "name"
        ).text = name

        # ======================================================
        # DESCRIPTION
        # ======================================================

        desc = ET.SubElement(
            offer,
            "description"
        )

        desc.text = description

        # ======================================================
        # URL
        # ======================================================

        url = (
            row.get("URL", "")
            or row.get("Посилання", "")
            or row.get("Slug", "")
        ).strip()

        if url:

            ET.SubElement(
                offer,
                "url"
            ).text = url

        # ======================================================
        # IMAGES
        # ======================================================

        max_images = int(
            config["max_images"]
        )

        for img in image_list[:max_images]:

            ET.SubElement(
                offer,
                "picture"
            ).text = img

        # ======================================================
        # ATTRIBUTES
        # ======================================================

        for i in range(1, 51):

            name_keys = [

                f"Назва {i} атрибуту",
                f"Attribute {i} name",

            ]

            value_keys = [

                f"{i} значення атрибуту",
                f"Attribute {i} value",

            ]

            attr_name = ""

            attr_value = ""

            for k in name_keys:

                if k in row:

                    attr_name = row[k].strip()

                    if attr_name:
                        break

            for k in value_keys:

                if k in row:

                    attr_value = row[k].strip()

                    if attr_value:
                        break

            if not attr_name:
                continue

            if not attr_value:
                continue

            ET.SubElement(

                offer,

                "param",

                {
                    "name": attr_name
                }

            ).text = attr_value

        # ======================================================
        # SUCCESS
        # ======================================================

        stats["exported"] += 1

        logging.info(
            f"Exported: {sku}"
        )
# ======================================================
# END CSV LOOP
# ======================================================

logging.info("--------------------------------")
logging.info("CSV reading finished")
logging.info("--------------------------------")

# ======================================================
# ERRORS CSV
# ======================================================

if config.get("create_errors_file", True):

    if len(errors) > 0:

        with open(
            "errors.csv",
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as f:

            writer = csv.writer(f)

            writer.writerow([
                "SKU",
                "Error"
            ])

            for item in errors:

                writer.writerow([
                    item.get("sku", ""),
                    item.get("error", "")
                ])

        logging.info(
            f"errors.csv created ({len(errors)} records)"
        )

# ======================================================
# PRETTY XML
# ======================================================

try:

    ET.indent(
        catalog,
        space="    ",
        level=0
    )

except Exception:
    pass

# ======================================================
# SAVE XML
# ======================================================

tree = ET.ElementTree(catalog)

tree.write(
    config["output_file"],
    encoding="utf-8",
    xml_declaration=True
)

logging.info(
    f"XML saved: {config['output_file']}"
)

# ======================================================
# SUMMARY
# ======================================================

print()
print("=" * 60)
print("           ROZETKA EXPORT")
print("=" * 60)

print(
    f"Всего товаров:        {stats['total']}"
)

print(
    f"Экспортировано:       {stats['exported']}"
)

print(
    f"Пропущено:            {stats['skipped']}"
)

print(
    f"Без цены:             {stats['no_price']}"
)

print(
    f"Без изображения:      {stats['no_image']}"
)

print(
    f"Дубликаты SKU:        {stats['duplicate_sku']}"
)

print(
    f"Ошибок:               {stats['errors']}"
)

print()

print(
    f"XML файл: {config['output_file']}"
)

if config.get("create_errors_file", True):

    if len(errors):

        print(
            f"errors.csv: {len(errors)}"
        )

print("=" * 60)

# ======================================================
# LOG
# ======================================================

logging.info("===============================")
logging.info("EXPORT FINISHED")
logging.info("===============================")

logging.info(
    f"Total: {stats['total']}"
)

logging.info(
    f"Exported: {stats['exported']}"
)

logging.info(
    f"Skipped: {stats['skipped']}"
)

logging.info(
    f"No price: {stats['no_price']}"
)

logging.info(
    f"No image: {stats['no_image']}"
)

logging.info(
    f"Duplicate SKU: {stats['duplicate_sku']}"
)

logging.info(
    f"Errors: {stats['errors']}"
)

logging.info("===============================")

print()
print("Done.")
