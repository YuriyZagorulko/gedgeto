"""
parsers.py

Парсеры прайсов поставщиков.
"""

from pathlib import Path
import json
import xml.etree.ElementTree as ET

from utils import normalize_text


# ==========================================================
# PUBLIC
# ==========================================================

def can_parse(file):
    """
    Проверяет, можно ли парсить файл.
    Возвращает False для нетоварных файлов
    (например, категории, конфиги).
    """

    file = Path(file)
    suffix = file.suffix.lower()

    if suffix == ".json":
        return _can_parse_dclink(file)

    if suffix in (".xml", ".yml"):
        return True  # itlink

    return False


def parse_file(file):
    """
    Парсит файл и возвращает строки атрибутов.
    """

    file = Path(file)
    suffix = file.suffix.lower()

    if suffix == ".json":
        yield from parse_dclink(file)

    elif suffix in (".xml", ".yml"):
        yield from parse_itlink(file)

    else:
        raise Exception(f"Unsupported file: {file}")


# ==========================================================
# ITLINK
# ==========================================================

def parse_itlink(file):
    """
    Yield: supplier, sku, product_idx, attribute, value
    """

    tree = ET.parse(file)
    root = tree.getroot()

    supplier = file.parent.name.lower()

    for offer_idx, offer in enumerate(root.findall(".//offer")):

        sku = normalize_text(
            offer.findtext("vendorCode")
            or
            offer.findtext("id")
            or
            ""
        )

        for param in offer.findall("param"):

            attribute = normalize_text(
                param.attrib.get("name")
            )

            value = normalize_text(
                param.text
            )

            if not attribute:
                continue

            if not value:
                continue

            yield {
                "supplier": supplier,
                "sku": sku,
                "product_idx": offer_idx,
                "attribute": attribute,
                "value": value
            }


# ==========================================================
# DCLINK
# ==========================================================

def _can_parse_dclink(file):
    """
    Проверяет, что json-файл содержит product_code
    (товары, а не категории/конфиги).
    """

    try:
        with open(file, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return False

    if not isinstance(data, list) or len(data) == 0:
        return False

    # Товарный файл должен иметь product_code
    first = data[0]
    if not isinstance(first, dict):
        return False

    return "product_code" in first


def parse_dclink(file):
    """
    Yield: supplier, sku, product_idx, attribute, value
    """

    supplier = file.parent.name.lower()

    with open(file, encoding="utf-8") as f:
        products = json.load(f)

    for product_idx, product in enumerate(products):

        sku = normalize_text(
            product.get("product_code")
        )

        options = product.get("options", [])

        for option in options:

            attribute = normalize_text(
                option.get("OptionName")
            )

            value = normalize_text(
                option.get("ValueName")
            )

            if not attribute:
                continue

            if not value:
                continue

            yield {
                "supplier": supplier,
                "sku": sku,
                "product_idx": product_idx,
                "attribute": attribute,
                "value": value
            }


# ==========================================================
# DETECT
# ==========================================================

def detect_supplier(file):
    """
    Detect supplier by parent folder name.
    """

    file = Path(file)
    parent = file.parent.name.lower()

    if parent == "dclink":
        return "dclink"

    if parent == "itlink":
        return "itlink"

    if file.suffix.lower() == ".json":
        return "dclink"

    return "itlink"