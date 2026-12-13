import time
import csv
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException

# ====== Setup Chrome Driver ======
service = Service(executable_path=r"D:/5th trimester/Data Wrangling/Wrangling Project/chromedriver-win64/chromedriver-win64/chromedriver.exe")
options = webdriver.ChromeOptions()
# Comment this if you want to see the browser
# options.add_argument("--headless")
driver = webdriver.Chrome(service=service, options=options)

# ====== Load URLs ======
product_urls = []
with open("TV_links.csv", "r", encoding="utf-8") as f:
    reader = csv.reader(f)
    next(reader)
    for row in reader:
        if row and row[0].startswith("http"):
            product_urls.append(row[0])

print(f"📦 Total product links to scrape reviews from: {len(product_urls)}")

# ====== Scraping Reviews Only ======
def scrape_reviews_only(product_url):
    driver.get(product_url)
    time.sleep(3)

    # Scroll to bottom to load reviews
    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
    time.sleep(4)

    # Try clicking "View All Reviews" if available
    try:
        view_all_btn = driver.find_element(By.CSS_SELECTOR, "div.pdp-review-summary a")
        driver.execute_script("arguments[0].click();", view_all_btn)
        time.sleep(3)
    except NoSuchElementException:
        pass

    reviews_data = []
    review_elements = driver.find_elements(By.CSS_SELECTOR, "div.item")

    for review in review_elements:
        try:
            name = review.find_element(By.CSS_SELECTOR, ".top span").text.strip()
        except:
            name = "N/A"
        try:
            date = review.find_element(By.CSS_SELECTOR, ".title.right").text.strip()
        except:
            date = "N/A"
        try:
            comment = review.find_element(By.CSS_SELECTOR, ".content").text.strip()
        except:
            comment = "N/A"
        try:
            stars = review.find_elements(By.CSS_SELECTOR, "img[src*='lazadaicon_star_fill']")
            rating = str(len(stars))
        except:
            rating = "N/A"

        reviews_data.append({
            "product_url": product_url,
            "reviewer": name,
            "rating": rating,
            "date": date,
            "comment": comment
        })

    return reviews_data

# ====== Save to CSV ======
with open("TV_reviews_only.csv", mode="w", newline="", encoding="utf-8") as file:
    fieldnames = ["product_url", "reviewer", "rating", "date", "comment"]
    writer = csv.DictWriter(file, fieldnames=fieldnames)
    writer.writeheader()

    for i, url in enumerate(product_urls, 1):
        print(f"\n🔍 Scraping reviews for {i}/{len(product_urls)}: {url}")
        try:
            reviews = scrape_reviews_only(url)
            for review in reviews:
                writer.writerow(review)
        except Exception as e:
            print(f"❌ Error scraping {url}: {e}")
            continue

driver.quit()
print("\n✅ Done scraping reviews! Data saved to TV_reviews_only.csv")
