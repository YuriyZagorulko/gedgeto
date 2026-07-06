"""
mapping.py

Загрузка и сохранение всех файлов маппинга.
"""

from pathlib import Path
import csv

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


def load_allowed_attributes(csv_path):
    """
    Загружает разрешенные атрибуты из WooCommerce CSV.
    Возвращает set с нормализованными именами атрибутов.
    """
    allowed = set()

    try:
        with open(csv_path, encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                name = row.get("Name", "").strip()
                if name:
                    allowed.add(name)
    except Exception:
        pass

    return allowed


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

        # WooCommerce global attributes CSV (source of truth for allowed attributes)
        self.woocommerce_csv = (
            self.data_dir /
            "woocommerce_global_attributes.csv"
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

        # Load allowed attributes from WooCommerce CSV
        self.allowed_attributes = load_allowed_attributes(
            self.woocommerce_csv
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

    def is_allowed(
        self,
        attribute
    ):
        """
        Проверяет, разрешен ли атрибут.
        Разрешен если:
        1. Есть в allowed_attributes (из WooCommerce CSV), или
        2. Маппится в разрешенный атрибут через attribute_mapping
        """
        if attribute in self.allowed_attributes:
            return True

        # Check if this attribute maps to an allowed one
        mapped = self.attribute_mapping.get(attribute, attribute)
        if mapped in self.allowed_attributes:
            return True

        return False

    def map_attribute(
        self,
        attribute
    ):

        if attribute in self.attribute_remove:
            return None

        mapped = self.attribute_mapping.get(
            attribute,
            attribute
        )

        # Only allow attributes that are in WooCommerce CSV
        # or map to something in WooCommerce CSV
        if mapped not in self.allowed_attributes:
            return None

        return mapped

    def is_new_attribute_allowed(
        self,
        attribute
    ):
        """
        Проверяет, можно ли добавлять НОВЫЙ атрибут в attributes_final.json.
        Разрешено только если атрибут есть в WooCommerce CSV.
        """
        return attribute in self.allowed_attributes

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
    # DEDUPLICATION
    # =======================================================

    def deduplicate_attributes(self):
        """
        Находит и объединяет дублирующиеся атрибуты в value_mapping.
        """

        report = {"merged": [], "removed": []}

        # Build alias -> canonical map
        canonical_map = {}
        for alias, canonical in self.attribute_mapping.items():
            if alias != canonical:
                canonical_map[alias] = canonical

        # Collect aliases that exist in value_mapping
        to_merge = []
        for alias, canonical in canonical_map.items():
            if alias in self.value_mapping:
                to_merge.append((alias, canonical))

        # Merge duplicates
        for alias, canonical in to_merge:
            if alias == canonical:
                continue

            alias_values = self.value_mapping.get(alias, {})
            if not alias_values:
                continue

            if canonical not in self.value_mapping:
                self.value_mapping[canonical] = {}

            merged_count = 0
            for value, mapped_value in alias_values.items():
                if value not in self.value_mapping[canonical]:
                    self.value_mapping[canonical][value] = mapped_value
                    merged_count += 1

            if alias in self.value_mapping:
                del self.value_mapping[alias]

            report["merged"].append({
                "from": alias,
                "to": canonical,
                "values_merged": merged_count
            })

        # Remove empty categories (except __global__)
        empty_keys = [
            k for k, v in self.value_mapping.items()
            if not v and k != "__global__"
        ]
        for key in empty_keys:
            del self.value_mapping[key]
            report["removed"].append(key)

        return report

    # =======================================================
    # SYNC ALLOWED ATTRIBUTES
    # =======================================================

    def sync_allowed_attributes(self):
        """
        Обновляет attributes_final.json:
        - Добавляет новые разрешенные атрибуты (канонические) из WooCommerce CSV
        - НЕ удаляет существующие атрибуты/алиасы

        Возвращает отчет: {"added": [...], "removed": [...]}
        """
        report = {"added": [], "removed": []}

        allowed_keys = set(self.allowed_attributes)

        # Собираем существующие канонические имена (key == value)
        existing_canonical = {
            k for k, v in self.attribute_mapping.items()
            if k == v
        }

        # Добавляем только новые канонические имена из WooCommerce CSV
        to_add = allowed_keys - existing_canonical
        for key in to_add:
            self.attribute_mapping[key] = key
            report["added"].append(key)

        # Ничего не удаляем — сохраняем существующие алиасы
        return report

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