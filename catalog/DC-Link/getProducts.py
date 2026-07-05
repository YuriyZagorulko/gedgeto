import hashlib
import json
import os
import time
import requests


def load_env():
    env_path = os.path.join(
        os.path.dirname(__file__), "../.env"
    )
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            key, _, value = line.partition("=")
            os.environ[key.strip()] = value.strip().strip('"')


load_env()

LOGIN = os.environ["LOGIN"]
PASSWORD = os.environ["PASSWORD"]

BASE_URL = "https://cerebro.dclink.ua"


CATEGORY_IDS = [
    1371,
    1379,
]


LIMIT = 1000


class DClinkAPI:

    def __init__(self, login, password):
        self.login = login
        self.password = password
        self.sid = None


    def login_api(self):

        password_md5 = hashlib.md5(
            self.password.encode("utf-8")
        ).hexdigest()


        response = requests.post(
            f"{BASE_URL}/auth",
            json={
                "login": self.login,
                "password": password_md5
            },
            timeout=30
        )


        response.raise_for_status()

        data = response.json()


        if data["status"] != 1:
            raise Exception(data)


        self.sid = data["result"]

        print(f"SID: {self.sid}")



    def get_categories(self):

        response = requests.get(
            f"{BASE_URL}/categories/{self.sid}",
            params={
                "lang": "ua"
            },
            timeout=30
        )


        response.raise_for_status()

        return response.json()["result"]



    def get_products(self, category_id):

        products = []

        offset = 0


        while True:

            response = requests.get(
                f"{BASE_URL}/products/{category_id}/{self.sid}",
                params={
                    "lang": "ua",
                    "limit": LIMIT,
                    "offset": offset
                },
                timeout=60
            )


            response.raise_for_status()


            result = response.json()["result"]

            chunk = result["list"]


            if not chunk:
                break


            products.extend(chunk)


            print(
                f"Category {category_id}: "
                f"{len(products)} products loaded"
            )


            if len(chunk) < LIMIT:
                break


            offset += LIMIT

            time.sleep(0.2)


        return products



    def get_products_content(self, product_ids):

        all_content = []

        batch_size = 500


        total = len(product_ids)


        for i in range(0, total, batch_size):

            batch = product_ids[i:i + batch_size]


            ids = ",".join(
                map(str, batch)
            )


            print(
                f"Loading attributes "
                f"{i + 1}-{min(i + batch_size, total)} "
                f"of {total}"
            )


            response = requests.post(
                f"{BASE_URL}/products/content/{self.sid}",
                json={
                    "lang": "ua",
                    "productIDs": ids
                },
                headers={
                    "Content-Type": "application/json"
                },
                timeout=120
            )


            if response.status_code != 200:

                print(
                    "Failed batch:",
                    ids[:200]
                )

                print(
                    response.text
                )

                continue


            data = response.json()


            if data.get("status") == 1:

                all_content.extend(
                    data["result"]
                )


            time.sleep(0.2)


        return all_content

def main():

    api = DClinkAPI(
        LOGIN,
        PASSWORD
    )


    api.login_api()


    categories = api.get_categories()


    categories_dict = {
        c["categoryID"]: c["name"]
        for c in categories
    }


    all_products = {}


    # ==========================
    # Получаем товары
    # ==========================

    for category_id in CATEGORY_IDS:


        print(
            f"\nLoading category {category_id} "
            f"- {categories_dict.get(category_id)}"
        )


        try:

            products = api.get_products(
                category_id
            )


            for product in products:

                all_products[
                    product["productID"]
                ] = product


        except Exception as e:

            print(
                f"Category error {category_id}: {e}"
            )


    products_list = list(
        all_products.values()
    )


    print(
        f"\nProducts without attributes: "
        f"{len(products_list)}"
    )



    # ==========================
    # Получаем характеристики
    # ==========================

    product_ids = [
        p["productID"]
        for p in products_list
    ]


    print(
        "Loading product attributes..."
    )


    content = api.get_products_content(
        product_ids
    )


    content_map = {
        p["productID"]: p
        for p in content
    }



    # ==========================
    # Добавляем options
    # ==========================

    for product in products_list:

        full_product = content_map.get(
            product["productID"]
        )


        if full_product:

            product["description"] = (
                full_product.get(
                    "description"
                )
            )


            product["options"] = (
                full_product.get(
                    "options",
                    []
                )
            )


            product["images"] = (
                full_product.get(
                    "images",
                    []
                )
            )



    print(
        f"Products with attributes: "
        f"{len(products_list)}"
    )



    with open(
        "dclink_products.json",
        "w",
        encoding="utf-8"
    ) as f:


        json.dump(
            products_list,
            f,
            ensure_ascii=False,
            indent=2
        )


    print(
        "\nSaved dclink_products.json"
    )



if __name__ == "__main__":
    main()
