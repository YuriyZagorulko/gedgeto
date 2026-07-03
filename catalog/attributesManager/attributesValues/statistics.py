"""
statistics.py

Сбор статистики по атрибутам.
"""

from collections import defaultdict


class Statistics:

    def __init__(self):

        self.products = 0

        self.attributes = 0

        self.removed = 0

        self.mapped = 0

        self.new_values = 0

        self.new_attributes = 0

        self.suppliers = set()

        #
        # Все значения атрибутов
        #
        self.attribute_values = defaultdict(set)

        #
        # Частота значений
        #
        self.attribute_counter = defaultdict(
            lambda: defaultdict(int)
        )

        #
        # Новые значения
        #
        self.new_value_report = defaultdict(dict)

        #
        # Новые атрибуты
        #
        self.unknown_attributes = set()

        #
        # Статистика поставщиков
        #
        self.supplier_products = defaultdict(int)

        self.supplier_attributes = defaultdict(int)

    # ==========================================================
    # PRODUCT
    # ==========================================================

    def add_product(self, supplier):

        self.products += 1

        self.suppliers.add(supplier)

        self.supplier_products[supplier] += 1

    # ==========================================================
    # ATTRIBUTE
    # ==========================================================

    def add_attribute(
        self,
        supplier,
        attribute,
        value
    ):

        self.attributes += 1

        self.supplier_attributes[supplier] += 1

        self.attribute_values[
            attribute
        ].add(value)

        self.attribute_counter[
            attribute
        ][value] += 1

    # ==========================================================
    # REMOVED
    # ==========================================================

    def add_removed(self):

        self.removed += 1

    # ==========================================================
    # MAPPED
    # ==========================================================

    def add_mapping(self):

        self.mapped += 1

    # ==========================================================
    # NEW ATTRIBUTE
    # ==========================================================

    def add_unknown_attribute(
        self,
        attribute
    ):

        self.unknown_attributes.add(attribute)

    # ==========================================================
    # NEW VALUE
    # ==========================================================

    def add_new_value(
        self,
        attribute,
        value
    ):

        self.new_values += 1

        self.new_value_report[
            attribute
        ][value] = value

    # ==========================================================
    # EXPORT
    # ==========================================================

    def export_attribute_statistics(self):

        result = {}

        for attribute in sorted(
            self.attribute_counter
        ):

            result[attribute] = dict(

                sorted(

                    self.attribute_counter[
                        attribute
                    ].items(),

                    key=lambda x: (

                        -x[1],
                        x[0]

                    )

                )

            )

        return result

    def export_new_values(self):

        return dict(

            sorted(

                self.new_value_report.items()

            )

        )

    def export_unknown_attributes(self):

        return sorted(

            self.unknown_attributes

        )

    # ==========================================================
    # PRINT
    # ==========================================================

    def print_report(self):

        print()

        print("=" * 60)

        print("ATTRIBUTE ANALYSIS")

        print("=" * 60)

        print(f"Products scanned      : {self.products}")

        print(f"Attributes scanned    : {self.attributes}")

        print(f"Removed attributes    : {self.removed}")

        print(f"Mapped attributes     : {self.mapped}")

        print(f"New values            : {self.new_values}")

        print(f"Unique attributes     : {len(self.attribute_values)}")

        print()

        print("=" * 60)

        print("SUPPLIERS")

        print("=" * 60)

        for supplier in sorted(self.suppliers):

            print(
                f"{supplier:25}"
                f"{self.supplier_products[supplier]:10} products"
                f"{self.supplier_attributes[supplier]:10} attributes"
            )

        print()

        print("=" * 60)

        print("TOP ATTRIBUTES")

        print("=" * 60)

        top = sorted(

            self.attribute_values.items(),

            key=lambda x: len(x[1]),

            reverse=True

        )

        for attribute, values in top[:30]:

            print(

                f"{attribute:40}"

                f"{len(values):5} values"

            )
