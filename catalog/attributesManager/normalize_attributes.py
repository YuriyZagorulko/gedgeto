import json
import os


# =========================
# CONFIG
# =========================

INPUT_FILE = "attributes_found.json"
OUTPUT_FILE = "attribute_normalization.json"


# =========================
# LOAD ATTRIBUTES
# =========================

with open(
    INPUT_FILE,
    "r",
    encoding="utf-8"
) as f:

    attributes = json.load(f)


# =========================
# LOAD EXISTING NORMALIZATION
# =========================

if os.path.exists(OUTPUT_FILE):

    with open(
        OUTPUT_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        normalization = json.load(f)

else:

    normalization = {}


# =========================
# ADD NEW ATTRIBUTES
# =========================

added = 0

for attribute in sorted(attributes):

    if attribute not in normalization:

        normalization[attribute] = attribute
        added += 1


# =========================
# SORT
# =========================

normalization = dict(
    sorted(
        normalization.items(),
        key=lambda x: x[0].lower()
    )
)


# =========================
# SAVE
# =========================

with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        normalization,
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

print(f"Total attributes: {len(normalization)}")
print(f"New attributes added: {added}")
print(f"Saved to: {OUTPUT_FILE}")
