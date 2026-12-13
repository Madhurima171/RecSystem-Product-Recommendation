import os
import re
import sqlite3
import urllib.request
import pandas as pd

BASE_DIR = os.path.dirname(__file__)
DB_PATH = os.path.join(BASE_DIR, 'database.db')
IMG_DIR = os.path.join(BASE_DIR, 'static', 'product_images')
os.makedirs(IMG_DIR, exist_ok=True)

BACKUP_IMAGES = {
    'Earbuds': [
        "https://images.unsplash.com/photo-1590658268037-6bf12165a8df?w=600&auto=format&fit=crop&q=80",
        "https://images.unsplash.com/photo-1606220588913-b3aacb4d2f46?w=600&auto=format&fit=crop&q=80",
        "https://images.unsplash.com/photo-1572536147248-ac59a8abfa4b?w=600&auto=format&fit=crop&q=80"
    ],
    'TV': [
        "https://images.unsplash.com/photo-1593359677879-a4bb92f829d1?w=600&auto=format&fit=crop&q=80",
        "https://images.unsplash.com/photo-1509281373149-e957c6296406?w=600&auto=format&fit=crop&q=80",
        "https://images.unsplash.com/photo-1461151304267-38535e780c79?w=600&auto=format&fit=crop&q=80"
    ],
    'Phone': [
        "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?w=600&auto=format&fit=crop&q=80",
        "https://images.unsplash.com/photo-1592750475338-74b7b21085ab?w=600&auto=format&fit=crop&q=80",
        "https://images.unsplash.com/photo-1580910051074-3eb694886505?w=600&auto=format&fit=crop&q=80"
    ],
    'Accessories': [
        "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=600&auto=format&fit=crop&q=80",
        "https://images.unsplash.com/photo-1583394838336-acd977736f90?w=600&auto=format&fit=crop&q=80",
        "https://images.unsplash.com/photo-1546435770-a3e426bf472b?w=600&auto=format&fit=crop&q=80"
    ]
}

def clean_image_url(url):
    if not url or not isinstance(url, str):
        return None
    url = url.strip()
    if "TB1oP2bbQvoK1RjSZFNXXcxMVXa-300-200.png" in url:
        return None
    cleaned = re.sub(r'_\d+x\d+.*$', '', url)
    return cleaned

def find_file(filename):
    p1 = os.path.join(BASE_DIR, filename)
    if os.path.exists(p1):
        return p1
    for root, dirs, files in os.walk(BASE_DIR):
        if filename in files:
            return os.path.join(root, filename)
    return None

def setup_database():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            category TEXT,
            description TEXT,
            image TEXT
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            first_name TEXT,
            last_name TEXT,
            phone TEXT,
            email TEXT,
            security_question TEXT,
            security_answer TEXT,
            username TEXT,
            password TEXT,
            role TEXT DEFAULT 'user'
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS product_reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            product_id INTEGER,
            rating REAL,
            review TEXT,
            sentiment TEXT
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_activity (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            product_id INTEGER,
            action_type TEXT,
            action_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute("DELETE FROM users")
    cursor.execute("INSERT INTO users (id, first_name, last_name, username, password, role, email) VALUES (1, 'Admin', 'User', 'admin@gmail.com', '1234', 'admin', 'admin@gmail.com')")
    cursor.execute("INSERT INTO users (id, first_name, last_name, username, password, role, email) VALUES (2, 'Madhurima', 'Meghamala', 'madhu@gmail.com', '1234', 'user', 'madhu@gmail.com')")
    cursor.execute("DELETE FROM products")

    sources = [
        ('earbuds_daraz_products.csv', 'Earbuds', 25),
        ('TV_daraz_products.csv', 'TV', 25),
        ('daraz_smartphones_page1.csv', 'Phone', 25),
        ('mobile_accessories_pickaboo.csv', 'Accessories', 25)
    ]

    cols = ['product_name', 'brand', 'discounted_price', 'listed_price', 'discount_percent', 
            'warranty_info', 'availability', 'seller_name', 'average_rating', 'rating_count', 
            'image_url', 'product_url', 'product_description', 'reviews']

    headers = {'User-Agent': 'Mozilla/5.0'}
    total_added = 0

    for fname, category, limit in sources:
        fpath = find_file(fname)
        if not fpath:
            continue

        try:
            df = pd.read_csv(fpath)
            if 'product_name' not in df.columns:
                df = pd.read_csv(fpath, names=cols, header=None)
        except:
            continue

        added_for_cat = 0
        for idx, row in df.iterrows():
            if added_for_cat >= limit:
                break

            name = str(row.get('product_name') or row.get('name') or row.get('title') or '').strip()
            if not name or name.lower() == 'nan' or name == 'N/A' or len(name) < 3:
                continue

            brand = str(row.get('brand') or 'Brand').strip()
            price = str(row.get('discounted_price') or row.get('price') or '').strip()
            desc = f"{name} by {brand}. Price: {price}. High quality {category} with verified performance."

            raw_url = str(row.get('image_url') or row.get('image') or '').strip()
            hd_url = clean_image_url(raw_url)

            backup_list = BACKUP_IMAGES.get(category, BACKUP_IMAGES['Accessories'])
            if not hd_url or not hd_url.startswith('http'):
                hd_url = backup_list[added_for_cat % len(backup_list)]

            img_filename = f"{category.lower()}_{added_for_cat+1}.jpg"
            img_filepath = os.path.join(IMG_DIR, img_filename)

            try:
                req = urllib.request.Request(hd_url, headers=headers)
                with urllib.request.urlopen(req, timeout=6) as response, open(img_filepath, 'wb') as out:
                    out.write(response.read())
            except:
                try:
                    fallback_url = backup_list[added_for_cat % len(backup_list)]
                    req = urllib.request.Request(fallback_url, headers=headers)
                    with urllib.request.urlopen(req, timeout=6) as response, open(img_filepath, 'wb') as out:
                        out.write(response.read())
                except:
                    img_filename = "default.jpg"

            cursor.execute(
                "INSERT INTO products (name, category, description, image) VALUES (?, ?, ?, ?)",
                (name, category, desc, img_filename)
            )
            added_for_cat += 1
            total_added += 1

    cursor.execute("DELETE FROM user_activity")
    cursor.execute("DELETE FROM product_reviews")
    for pid in range(1, min(25, total_added + 1)):
        cursor.execute("INSERT INTO user_activity (user_id, product_id, action_type) VALUES (2, ?, 'recommendation')", (pid,))
        
    cursor.execute("INSERT INTO product_reviews (user_id, product_id, rating, review, sentiment) VALUES (2, 1, 5, 'awesome and excellent product', 'Positive')")
    cursor.execute("INSERT INTO product_reviews (user_id, product_id, rating, review, sentiment) VALUES (2, 2, 4, 'great quality and fast delivery', 'Positive')")
    cursor.execute("INSERT INTO product_reviews (user_id, product_id, rating, review, sentiment) VALUES (2, 3, 2, 'poor quality terrible experience', 'Negative')")

    conn.commit()
    conn.close()
    print(f"Total {total_added} products imported across categories.")

if __name__ == '__main__':
    setup_database()