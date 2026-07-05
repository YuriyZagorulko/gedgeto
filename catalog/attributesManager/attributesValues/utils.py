"""
utils.py

Общие функции для Attribute Analyzer
"""

from pathlib import Path
import json


# ==========================================================
# JSON
# ==========================================================

def load_json(path, default=None):
    """
    Загружает JSON.
    Если файла нет — возвращает default.
    """

    path = Path(path)

    if not path.exists():
        return {} if default is None else default

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    """
    Красиво сохраняет JSON.
    """

    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=4,
            sort_keys=True
        )


# ==========================================================
# FILES
# ==========================================================

def find_supplier_files(directory, extensions=None):
    """
    Рекурсивно ищет все файлы поставщиков.
    """

    if extensions is None:
        extensions = {
            ".xml",
            ".yml",
            ".json"
        }

    directory = Path(directory)

    files = []

    for file in directory.rglob("*"):

        if file.suffix.lower() in extensions:
            files.append(file)

    return sorted(files)


# ==========================================================
# STRINGS
# ==========================================================

def normalize_text(text):
    """
    Нормализует строку.
    """

    if text is None:
        return ""

    text = str(text)

    text = text.replace("\xa0", " ")

    text = " ".join(text.split())

    return text.strip()


# ==========================================================
# ATTRIBUTE HELPERS
# ==========================================================

def unique_append(dictionary, key, value):
    """
    Добавляет значение в множество.
    """

    if key not in dictionary:
        dictionary[key] = set()

    dictionary[key].add(value)


def increase_counter(dictionary, key, value):
    """
    Увеличивает счетчик значения.
    """

    if key not in dictionary:
        dictionary[key] = {}

    dictionary[key][value] = dictionary[key].get(value, 0) + 1


# ==========================================================
# ATTRIBUTE MAPPING
# ==========================================================

def normalize_attribute_name(
    name,
    remove_set,
    mapping
):
    """
    Применяет:

    1) attribute_remove.json (original name)

    2) attributes_final.json

    3) attribute_remove.json (mapped name)

    Возвращает None если атрибут удален.
    """

    name = normalize_text(name)

    if not name:
        return None

    if name in remove_set:
        return None

    mapped = mapping.get(name, name)

    # Also check if the mapped name is in the remove set
    if mapped in remove_set:
        return None

    return mapped


def normalize_attribute_value(
    attribute,
    value,
    value_mapping
):
    """
    Применяет attribute_value_mapping.json
    """

    value = normalize_text(value)

    if not value:
        return ""

    attribute_rules = value_mapping.get(
        attribute,
        {}
    )

    if value in attribute_rules:
        return attribute_rules[value]

    global_rules = value_mapping.get(
        "__global__",
        {}
    )

    if value in global_rules:
        return global_rules[value]

    return value


def ensure_mapping_entry(
    attribute,
    value,
    value_mapping
):
    """
    Добавляет новое значение
    если его еще нет.

    Возвращает True если было добавлено.
    """

    if attribute not in value_mapping:
        value_mapping[attribute] = {}

    if value not in value_mapping[attribute]:
        value_mapping[attribute][value] = value
        return True

    return False


# ==========================================================
# REPORTS
# ==========================================================

def print_header(title):
    print()
    print("=" * 60)
    print(title)
    print("=" * 60)


def print_stat(name, value):
    print(f"{name:<35}{value}")
