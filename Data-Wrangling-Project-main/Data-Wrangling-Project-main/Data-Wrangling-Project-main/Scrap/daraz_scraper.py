import time
import json
import csv
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException

# === Config ===
DRIVER_PATH = "D:/5th trimester/Data Wrangling/Wrangling Project/chromedriver-win64/chromedriver-win64/chromedriver.exe"

# === Setup WebDriver (Chrome) ===
options = Options()
options.add_argument("--headless")  # Set to False to debug visually
options.add_argument("--window-size=1920,1080")
options.add_argument("log-level=3")
driver = webdriver.Chrome(service=Service(DRIVER_PATH), options=options)

# === Scraper Function ===
def scrape_daraz_product(driver, url):
    driver.get(url)
    time.sleep(2)

    def safe_get_text(by, selector, default="N/A"):
        try:
            return driver.find_element(by, selector).text.strip()
        except NoSuchElementException:
            return default

    def safe_get_element(by, selector):
        try:
            return driver.find_element(by, selector)
        except NoSuchElementException:
            return None

    # Scroll to load dynamic content
    scroll_pause = 1
    last_height = driver.execute_script("return document.body.scrollHeight")
    for _ in range(5):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(scroll_pause)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height

    # Wait for product title
    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CLASS_NAME, "pdp-mod-product-badge-title"))
        )
    except:
        pass

    # === Product Info ===
    product_name = safe_get_text(By.CLASS_NAME, "pdp-mod-product-badge-title")
    brand = safe_get_text(By.CLASS_NAME, "pdp-product-brand__brand-link")
    discounted_price = safe_get_text(By.CLASS_NAME, "pdp-price_type_normal")
    listed_price = safe_get_text(By.CLASS_NAME, "pdp-price_type_deleted", discounted_price)
    discount_percent = safe_get_text(By.CLASS_NAME, "pdp-product-price__discount", "0%")
    seller_name = safe_get_text(By.CLASS_NAME, "seller-name__detail-name", "Daraz")

    # Warranty
    warranty_info = "Warranty info not found"
    try:
        warranty = driver.find_element(By.XPATH, "//div[contains(text(), 'Warranty')]")
        warranty_info = warranty.text.strip()
    except:
        pass

    # Description
    try:
        desc_element = driver.find_element(By.CSS_SELECTOR, "div.html-content.pdp-product-highlights")
        product_description = driver.execute_script("return arguments[0].innerText;", desc_element).strip()
    except:
        product_description = "Description not found"

    # Image
    image_el = safe_get_element(By.CSS_SELECTOR, "img.pdp-mod-common-image.gallery-preview-panel__image")
    image_url = image_el.get_attribute("src") if image_el else ""

    # Ratings
    try:
        average_rating = driver.find_element(By.CSS_SELECTOR, "span.score-average").text.strip()
    except:
        average_rating = "N/A"

    try:
        rating_count_raw = driver.find_element(By.CLASS_NAME, "pdp-review-summary__link").text.strip()
        rating_count = rating_count_raw.split()[-1]
    except:
        rating_count = "0"

    # === Reviews with Pagination Only from Review Section ===
    reviews = []
    seen_comments = set()
    page = 1

    while True:
        print(f"🔄 Scraping review page {page}...")
        time.sleep(2)

        review_blocks = driver.find_elements(By.CSS_SELECTOR, "div.item")
        for block in review_blocks:
            try:
                reviewer = block.find_element(By.CSS_SELECTOR, "div.middle span:nth-child(1)").text.strip()
                rating = str(len(block.find_elements(By.CSS_SELECTOR, "div.star span.full")))
                date = block.find_element(By.CSS_SELECTOR, "div.top span.title").text.strip()
                comment = block.find_element(By.CSS_SELECTOR, "div.content").text.strip()
                if comment and comment not in seen_comments:
                    reviews.append({
                        "reviewer": reviewer,
                        "rating": rating,
                        "date": date,
                        "comment": comment
                    })
                    seen_comments.add(comment)
            except:
                continue

        # ✅ Only interact with review section pagination
        try:
            review_pagination = driver.find_element(By.CSS_SELECTOR, "div.review-pagination")
            next_button = review_pagination.find_element(By.CSS_SELECTOR, "button.next")

            if "disabled" in next_button.get_attribute("class"):
                print("🚫 No more review pages.")
                break

            driver.execute_script("arguments[0].click();", next_button)
            page += 1
        except Exception as e:
            print("🚫 Failed to click next or no next page.", e)
            break

    return {
        "product_name": product_name,
        "brand": brand,
        "discounted_price": discounted_price,
        "listed_price": listed_price,
        "discount_percent": discount_percent,
        "warranty_info": warranty_info,
        "availability": "N/A",
        "seller_name": seller_name,
        "average_rating": average_rating,
        "rating_count": rating_count,
        "image_url": image_url,
        "product_url": url,
        "product_description": product_description.replace("\n", " "),
        "reviews": json.dumps(reviews, ensure_ascii=False)
    }

# === Load Product URLs (All) ===
product_urls = []
with open("earbuds_links.csv", "r", encoding="utf-8") as f:
    reader = csv.reader(f)
    next(reader)
    for row in reader:
        if row and row[0].startswith("http"):
            product_urls.append(row[0])

print(f"🔗 Loaded {len(product_urls)} product links.")

# === Save to CSV ===
with open("earbuds_final.csv", mode="w", newline="", encoding="utf-8") as file:
    fieldnames = [
        "product_name", "brand", "discounted_price", "listed_price", "discount_percent",
        "warranty_info", "availability", "seller_name", "average_rating", "rating_count",
        "image_url", "product_url", "product_description", "reviews"
    ]
    writer = csv.DictWriter(file, fieldnames=fieldnames)
    writer.writeheader()

    for i, url in enumerate(product_urls, 1):
        print(f"\n📦 Scraping {i}/{len(product_urls)}: {url}")
        try:
            data = scrape_daraz_product(driver, url)
            writer.writerow(data)
            file.flush()
            print(f"✅ Scraped {len(json.loads(data['reviews']))} reviews | Rating: {data['average_rating']}")
        except Exception as e:
            print(f"❌ Error scraping {url}: {e}")

driver.quit()
print("\n✅ All done! Saved to 'earbuds_final.csv'")
