"""
mapping.py

Загрузка и сохранение всех файлов маппинга.
"""

from pathlib import Path

from utils import (
    load_json,
    save_json
)


# Максимальная длина значения атрибута
# Всё длиннее — не атрибут, а описание
MAX_VALUE_LENGTH = 150

# Значения-шум, которые не стоит добавлять в маппинг
NOISE_VALUES = {
    "-",
    "—",
    "немає даних",
    "немає даниих",
    "N/A",
    "n/a",
    "",
}

# Глобальные значения, общие для многих атрибутов
# Автоматически добавляются в __global__ при запуске
GLOBAL_MAPPING = {
    "є": "Є",
    "немає": "Немає",
    "нет": "Немає",
    "так": "Так",
    "ні": "Ні",
    "Немає даних": "Немає даних",
    "немає даних": "Немає даних",
    "Нет": "Немає",
    "не": "Немає",
    "no": "Ні",
    "No": "Ні",
    "yes": "Так",
    "Yes": "Так",
}


def _is_noise(value):
    """Проверяет, является ли значение шумом."""
    return value in NOISE_VALUES


def _is_too_long(value):
    """Проверяет, не слишком ли длинное значение."""
    return len(value) > MAX_VALUE_LENGTH


class MappingManager:

    def __init__(self, config_dir="../config"):

        self.config_dir = Path(config_dir)

        # attributes_final.json and attribute_remove.json are in
        # the parent of config_dir (e.g., attributesManager/attributes_final.json)
        self.data_dir = self.config_dir.parent

        self.attributes_file = (
            self.data_dir /
            "attributes_final.json"
        )

        self.remove_file = (
            self.data_dir /
            "attribute_remove.json"
        )

        self.values_file = (
            self.config_dir /
            "attribute_value_mapping.json"
        )

        self.load()

    # =======================================================
    # LOAD
    # =======================================================

    def load(self):

        self.attribute_mapping = load_json(
            self.attributes_file,
            {}
        )

        self.attribute_remove = set(
            load_json(
                self.remove_file,
                []
            )
        )

        self.value_mapping = load_json(
            self.values_file,
            {
                "__global__": {}
            }
        )

        # Гарантируем наличие __global__
        if "__global__" not in self.value_mapping:
            self.value_mapping["__global__"] = {}

        # Добавляем глобальные значения, которых ещё нет
        # (никогда не перезаписываем существующие)
        for key, val in GLOBAL_MAPPING.items():
            if key not in self.value_mapping["__global__"]:
                self.value_mapping["__global__"][key] = val

    # =======================================================
    # ATTRIBUTE NAME
    # =======================================================

    def is_removed(
        self,
        attribute
    ):

        return attribute in self.attribute_remove

    def map_attribute(
        self,
        attribute
    ):

        if attribute in self.attribute_remove:
            return None

        return self.attribute_mapping.get(
            attribute,
            attribute
        )

    # =======================================================
    # ATTRIBUTE VALUE
    # =======================================================

    def map_value(
        self,
        attribute,
        value
    ):

        if attribute in self.value_mapping:

            if value in self.value_mapping[attribute]:
                return self.value_mapping[attribute][value]

        if "__global__" in self.value_mapping:

            if value in self.value_mapping["__global__"]:
                return self.value_mapping["__global__"][value]

        return value

    # =======================================================
    # ADD NEW VALUE
    # =======================================================

    def ensure_value(
        self,
        attribute,
        value
    ):
        """
        Добавляет новое значение если его еще нет.
        Пропускает шумовые значения и слишком длинные.
        Возвращает True если было добавлено.
        """

        # Пропускаем шумовые значения
        if _is_noise(value):
            return False

        # Пропускаем слишком длинные значения (описания, а не атрибуты)
        if _is_too_long(value):
            return False

        if attribute not in self.value_mapping:
            self.value_mapping[attribute] = {}

        if value not in self.value_mapping[attribute]:

            self.value_mapping[attribute][value] = value

            return True

        return False

    # =======================================================
    # SAVE
    # =======================================================

    def save(self):

        save_json(
            self.values_file,
            self.value_mapping
        )

    # =======================================================
    # REPORT
    # =======================================================

    def save_new_values(
        self,
        filename,
        values
    ):

        save_json(
            filename,
            values
        )