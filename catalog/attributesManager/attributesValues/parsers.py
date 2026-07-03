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

def parse_file(file):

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
    Возвращает

    supplier
    sku
    attribute
    value
    """

    tree = ET.parse(file)
    root = tree.getroot()

    # Detect supplier by parent folder name
    supplier = file.parent.name.lower()

    for offer in root.findall(".//offer"):

        sku = (
            offer.findtext("vendorCode")
            or
            offer.findtext("id")
            or
            ""
        )

        sku = normalize_text(sku)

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
                "attribute": attribute,
                "value": value
            }


# ==========================================================
# DCLINK
# ==========================================================

def parse_dclink(file):
    """
    dclink_products.json
    """

    # Detect supplier by parent folder name
    supplier = file.parent.name.lower()

    with open(
        file,
        encoding="utf-8"
    ) as f:

        products = json.load(f)

    for product in products:

        sku = normalize_text(
            product.get("product_code")
        )

        options = product.get(
            "options",
            []
        )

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

    # Fallback: guess by format
    if file.suffix.lower() == ".json":
        return "dclink"

    return "itlink"
