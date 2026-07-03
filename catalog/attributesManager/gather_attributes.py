import xml.etree.ElementTree as ET
import json
from collections import Counter, defaultdict


# =========================
# CONFIG
# =========================

SUPPLIERS_XML = {
    "itlink": "../IT-link/itlink.yml",
}


SUPPLIERS_JSON = {
    "dclink": "../DC-Link/dclink_products.json",
}


OUTPUT_ATTRIBUTES = "attributes_found.json"
OUTPUT_VALUES = "attribute_values.json"
OUTPUT_CATEGORIES = "attribute_categories.json"
OUTPUT_MAPPING = "attribute_mapping.json"


# =========================
# STORAGE
# =========================

attribute_counter = Counter()

attribute_suppliers = defaultdict(set)

attribute_values = defaultdict(Counter)

attribute_categories = defaultdict(set)


# DCLINK IDs
attribute_mapping = defaultdict(
    lambda: {
        "option_id": None,
        "values": {}
    }
)


# =========================
# XML/YML SUPPLIERS
# =========================


for supplier, xml_file in SUPPLIERS_XML.items():

    print(f"Reading {supplier}...")


    tree = ET.parse(xml_file)
    root = tree.getroot()


    categories = {}

    for cat in root.findall(".//category"):

        categories[
            cat.attrib["id"]
        ] = cat.text or ""


    for offer in root.findall(".//offer"):


        category_id = offer.findtext(
            "categoryId",
            ""
        )

        category_name = categories.get(
            category_id,
            ""
        )


        for param in offer.findall("param"):


            name = (
                param.attrib.get("name")
                or ""
            ).strip()


            value = (
                param.text
                or ""
            ).strip()


            if not name or not value:
                continue


            if name == "Опис":
                continue



            attribute_counter[name] += 1


            attribute_suppliers[name].add(
                supplier
            )


            attribute_values[name][value] += 1


            if category_name:

                attribute_categories[name].add(
                    category_name
                )



# =========================
# DCLINK JSON
# =========================


for supplier, json_file in SUPPLIERS_JSON.items():

    print(f"Reading {supplier}...")


    with open(
        json_file,
        encoding="utf-8"
    ) as f:

        products = json.load(f)



    for product in products:


        category_name = str(
            product.get(
                "categoryID",
                ""
            )
        )


        for option in product.get(
            "options",
            []
        ):

            # старый формат
            if (
                "OptionID"
                not in option
            ):
                continue


            option_id = option[
                "OptionID"
            ]

            option_name = option[
                "OptionName"
            ].strip()


            value_id = option[
                "ValueID"
            ]

            value_name = option[
                "ValueName"
            ].strip()


            filter_id = option.get(
                "FilterID"
            )


            attribute_counter[
                option_name
            ] += 1


            attribute_suppliers[
                option_name
            ].add(
                supplier
            )


            attribute_values[
                option_name
            ][value_name] += 1



            attribute_mapping[
                option_name
            ][
                "option_id"
            ] = option_id



            attribute_mapping[
                option_name
            ][
                "values"
            ][
                value_name
            ] = {

                "value_id": value_id,

                "filter_id": filter_id

            }



# =========================
# EXPORT ATTRIBUTES
# =========================


attributes_json = {}


for name in sorted(attribute_counter):


    attributes_json[name] = {


        "count":
            attribute_counter[name],


        "suppliers":
            sorted(
                attribute_suppliers[name]
            )

    }



with open(
    OUTPUT_ATTRIBUTES,
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        attributes_json,
        f,
        ensure_ascii=False,
        indent=4
    )



# =========================
# EXPORT VALUES
# =========================


values_json = {}


for name in sorted(attribute_values):


    values_json[name] = dict(

        sorted(

            attribute_values[name].items(),

            key=lambda x:
                (
                    -x[1],
                    x[0]
                )

        )

    )



with open(
    OUTPUT_VALUES,
    "w",
    encoding="utf-8"
) as f:


    json.dump(
        values_json,
        f,
        ensure_ascii=False,
        indent=4
    )



# =========================
# EXPORT DCLINK MAPPING
# =========================


with open(
    OUTPUT_MAPPING,
    "w",
    encoding="utf-8"
) as f:


    json.dump(
        attribute_mapping,
        f,
        ensure_ascii=False,
        indent=4
    )



# =========================
# SUMMARY
# =========================


print()
print("==========================")
print("DONE")
print("==========================")


print(
    "Unique attributes:",
    len(attribute_counter)
)


print(
    "Files created:"
)


print(
    OUTPUT_ATTRIBUTES
)

print(
    OUTPUT_VALUES
)

print(
    OUTPUT_MAPPING
)
