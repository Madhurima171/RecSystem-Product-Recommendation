import time
import random
import csv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

# Edge driver path
edge_driver_path = r"C:/Users/User/Desktop/UIU/Spring 25/DS 3885/webscraping selenium/driver/msedgedriver.exe"

# Initialize driver
options = webdriver.EdgeOptions()
options.add_argument("--headless")
options.add_argument("--disable-blink-features=AutomationControlled")
driver = webdriver.Edge(service=Service(edge_driver_path), options=options)

# Target URL
base_url = "https://www.daraz.com.bd/headphones-headsets-accessories/?from=search_history&page=28&q=earbuds"
driver.get(base_url)

# Dismiss cookie popup if exists
try:
    WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.XPATH, "//button[text()='I understand']"))).click()
    print("✅ Cookie popup dismissed.")
except:
    print("ℹ️ No cookie popup.")

product_links = []
page = 1
max_retries = 3
retries = 0

# Open CSV file to save continuously
with open("product_links.csv", "w", newline='', encoding='utf-8') as file:
    writer = csv.writer(file)
    writer.writerow(["Product Link"])

    while True:
        print(f"\n🔄 Scraping page {page}...")

        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_all_elements_located((By.CSS_SELECTOR, "a[href*='/product-detail/']"))
            )

            products = driver.find_elements(By.CSS_SELECTOR, "a[href*='/product-detail/']")
            new_links = 0
            for p in products:
                href = p.get_attribute("href")
                if href and href not in product_links:
                    product_links.append(href)
                    writer.writerow([href])
                    new_links += 1

            print(f"✅ Collected {len(product_links)} product links so far. ({new_links} new on this page)")

            # Try clicking the "Next" button
            try:
                next_button = WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, "//button[@aria-label='Go to next page']"))
                )
                driver.execute_script("arguments[0].click();", next_button)
                page += 1
                retries = 0
                time.sleep(random.uniform(2.5, 5.5))
            except Exception as e:
                print("🚫 No more pages found or 'Next' button not clickable.")
                break

        except TimeoutException:
            print("⚠️ Timeout or error occurred.")
            retries += 1
            if retries >= max_retries:
                print("❌ Max retries reached. Stopping.")
                break
            else:
                print(f"🔁 Retrying page {page} ({retries}/{max_retries})...")
                time.sleep(random.uniform(5, 8))

print(f"\n🎉 Done! Total product links collected: {len(product_links)}")
driver.quit()
