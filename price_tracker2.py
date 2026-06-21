import selenium.webdriver as webdriver
import selenium.webdriver.common.by as by
import selenium.webdriver.support.ui as support_ui
import selenium.webdriver.support.expected_conditions as expected_conditions
import bs4
import datetime
import csv
import time
import sys
import os
import glob
import requests

sys.stdout.reconfigure(encoding="utf-8")

URL = "https://store.royalenfield.com/en/riding-gear/riding-jackets"
MAX_CSV_FILES = 5

today = datetime.datetime.now().strftime("%Y-%m-%d")
OUTPUT_FILE = f"royal_enfield_products_{today}.csv"

DISCORD_WEBHOOK_URL = "PASTE_YOUR_DISCORD_WEBHOOK_HERE"
def clean_price(price_text):
    cleaned_price = (
        price_text
        .replace("\u20b9", "")
        .replace(",", "")
        .strip()
    )

    if cleaned_price.isdigit():
        return int(cleaned_price)

    return ""

def read_products(csv_file):
    products = {}

    with open(csv_file, "r", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            product_url = row["product_url"]
            products[product_url] = row

    return products

def get_previous_csv_file():
    csv_files = glob.glob("royal_enfield_products_*.csv")
    csv_files.sort()

    if len(csv_files) == 0:
        return None

    return csv_files[-1]

def to_price_number(value):
    if value is None:
        return None

    value = str(value).strip()

    if value == "":
        return None

    try:
        return int(value)
    except ValueError:
        return None

def send_discord_alert(message):
    try:
        
        requests.post(
            DISCORD_WEBHOOK_URL,
            json={
                "content": message
            },
            timeout=10 
        )
    except Exception as error:
        print()
        print("DISCORD ERROR:")
        print(error)

def compare_prices(old_file, new_file):
    old_products = read_products(old_file)
    new_products = read_products(new_file)

    print()
    print("=" * 100)
    print("PRICE ALERTS")
    print("=" * 100)

    print("OLD FILE:")
    print(old_file)

    print("NEW FILE:")
    print(new_file)

    price_changed = False

    for product_url, new_product in new_products.items():

        if product_url not in old_products:
            print()
            print("NEW PRODUCT FOUND:")
            print(new_product["product_name"])
            print(product_url)
            discord_message = (
                "🆕 NEW PRODUCT FOUND\n\n"
                f"PRODUCT: {new_product['product_name']}\n"
                f"URL: {product_url}"
            )
            send_discord_alert(discord_message)
            continue

        old_product = old_products[product_url]

        old_price = to_price_number(old_product["price_number"])
        new_price = to_price_number(new_product["price_number"])

        if old_price is None or new_price is None:
            continue

        difference = new_price - old_price

        if difference < 0:
            price_changed = True

            print()
            print("PRICE DROPPED:")
            print("PRODUCT:")
            print(new_product["product_name"])
            print("OLD PRICE:")
            print(old_price)
            print("NEW PRICE:")
            print(new_price)
            print("REDUCED BY:")
            print(abs(difference))
            print("URL:")
            print(product_url)
            discord_message = (
                "🚨 PRICE DROPPED\n\n"
                f"PRODUCT: {new_product['product_name']}\n"
                f"OLD PRICE: ₹{old_price}\n"
                f"NEW PRICE: ₹{new_price}\n"
                f"REDUCED BY: ₹{abs(difference)}\n"
                f"URL: {product_url}"
            )
            send_discord_alert(discord_message)

        elif difference > 0:
            price_changed = True

            print()
            print("PRICE HIKED:")
            print("PRODUCT:")
            print(new_product["product_name"])
            print("OLD PRICE:")
            print(old_price)
            print("NEW PRICE:")
            print(new_price)
            print("INCREASED BY:")
            print(difference)
            print("URL:")
            print(product_url)

    for product_url, old_product in old_products.items():

        if product_url not in new_products:
            print()
            print("PRODUCT REMOVED:")
            print(old_product["product_name"])
            print(product_url)

    if not price_changed:
        print()
        print("NO PRICE CHANGES FOUND")

def keep_latest_csv_files():
    csv_files = glob.glob("royal_enfield_products_*.csv")
    csv_files.sort()

    while len(csv_files) > MAX_CSV_FILES:
        oldest_file = csv_files.pop(0)
        os.remove(oldest_file)

        print()
        print("DELETED OLD CSV FILE:")
        print(oldest_file)

previous_csv_file = get_previous_csv_file()

driver = webdriver.Chrome()
driver.maximize_window()

seen_products = set()
all_products = []

try:
    driver.get(URL)

    support_ui.WebDriverWait(driver, 20).until(
        expected_conditions.presence_of_element_located(
            (
                by.By.CLASS_NAME,
                "product-item-info"
            )
        )
    )

    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(2)

    product_number = 1
    no_new_product_rounds = 0
    max_no_new_product_rounds = 3
    scroll_round = 1

    while no_new_product_rounds < max_no_new_product_rounds:

        print()
        print("=" * 70)
        print(f"SCROLL ROUND : {scroll_round}")
        print("=" * 70)

        html = driver.page_source
        soup = bs4.BeautifulSoup(html, "html.parser")

        products = soup.find_all(class_="product-item-info")

        print("VISIBLE PRODUCTS:")
        print(len(products))

        new_products_this_round = 0

        for product in products:

            name = product.find(class_="product-item-link")

            if not name:
                continue

            product_name = name.get_text(strip=True)
            product_url = name.get("href")

            if not product_url or product_url in seen_products:
                continue

            seen_products.add(product_url)
            new_products_this_round += 1

            price = product.find(class_="price")

            if price:
                price_text = price.get_text(strip=True)
            else:
                price_text = "NO PRICE"

            price_number = clean_price(price_text)

            color_names = []
            color_urls = []

            color_swatches = product.find_all(class_="clr-swatch-option")

            for color in color_swatches:
                color_name = color.get("option-label")

                if color_name:
                    color_names.append(color_name)

                color_link = color.find("a")

                if color_link and color_link.get("href"):
                    color_urls.append(color_link.get("href"))

            product_data = {
                "product_number": product_number,
                "product_name": product_name,
                "product_url": product_url,
                "price_text": price_text,
                "price_number": price_number,
                "colors": ", ".join(color_names),
                "color_urls": " | ".join(color_urls),
            }

            all_products.append(product_data)

            print()
            print("=" * 100)
            print(f"PRODUCT NUMBER : {product_number}")
            print("=" * 100)

            print("PRODUCT NAME:")
            print(product_name)

            print("PRICE:")
            print(price_text)

            product_number += 1

        print()
        print("NEW PRODUCTS THIS ROUND:")
        print(new_products_this_round)

        if new_products_this_round == 0:
            no_new_product_rounds += 1
        else:
            no_new_product_rounds = 0

        driver.execute_script("window.scrollBy(0, 1200);")
        time.sleep(3)

        scroll_round += 1

    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "product_number",
                "product_name",
                "product_url",
                "price_text",
                "price_number",
                "colors",
                "color_urls",
            ],
        )

        writer.writeheader()
        writer.writerows(all_products)

    print()
    print("=" * 100)
    print("TOTAL UNIQUE PRODUCTS FOUND:")
    print(len(seen_products))
    print("SAVED CSV FILE:")
    print(OUTPUT_FILE)
    print("=" * 100)
    discord_message = (
        "✅ SCAN COMPLETED\n\n"
        f"TOTAL PRODUCTS FOUND: {len(seen_products)}\n"
        f"CSV FILE: {OUTPUT_FILE}"
    )
    send_discord_alert(discord_message)

    if previous_csv_file:
        compare_prices(previous_csv_file, OUTPUT_FILE)
    else:
        print()
        print("NO OLD CSV FILE FOUND.")
        print("Run this script again later to compare price changes.")

    keep_latest_csv_files()
    send_discord_alert("🧪 Discord webhook test successful")
finally:
    driver.quit()