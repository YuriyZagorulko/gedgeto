import hashlib
import os
import requests
import json
import csv

# =========================
# 🔐 CREDENTIALS
# =========================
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

JSON_OUTPUT = "dclink_categories.json"
CSV_OUTPUT = "dclink_categories.csv"


# =========================
# 🔑 LOGIN
# =========================
def login():
    password_md5 = hashlib.md5(
        PASSWORD.encode("utf-8")
    ).hexdigest()

    response = requests.post(
        f"{BASE_URL}/auth",
        json={
            "login": LOGIN,
            "password": password_md5
        },
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    if data["status"] != 1:
        raise Exception(f"Login failed: {data}")

    return data["result"]


# =========================
# 📦 GET CATEGORIES
# =========================
def get_categories(sid):
    response = requests.get(
        f"{BASE_URL}/categories/{sid}",
        params={"lang": "ua"},
        timeout=30
    )

    response.raise_for_status()

    return response.json()["result"]


# =========================
# 💾 SAVE JSON
# =========================
def save_json(categories):
    with open(JSON_OUTPUT, "w", encoding="utf-8") as f:
        json.dump(categories, f, ensure_ascii=False, indent=2)


# =========================
# 💾 SAVE CSV
# =========================
def save_csv(categories):
    with open(CSV_OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)

        writer.writerow(["categoryID", "name"])

        for c in categories:
            writer.writerow([
                c.get("categoryID", ""),
                c.get("name", "")
            ])


# =========================
# 🚀 MAIN
# =========================
def main():
    sid = login()
    categories = get_categories(sid)

    print(f"Найдено категорий: {len(categories)}\n")

    for category in categories:
        print(
            f"ID: {category['categoryID']} | "
            f"Название: {category['name']}"
        )

    save_json(categories)
    save_csv(categories)

    print("\n✅ Категории сохранены в:")
    print(f"- {JSON_OUTPUT}")
    print(f"- {CSV_OUTPUT}")


if __name__ == "__main__":
    main()
    

