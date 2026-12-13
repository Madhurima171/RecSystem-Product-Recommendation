import os
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, session, url_for
from db import get_connection
from recommender import (
    recommend,
    recommend_for_user,
    svd_collaborative_recommendations,
    hybrid_recommend,
    get_basket_recommendations,
    get_user_segmentation,
    analyze_sentiment,
    get_evaluation_metrics,
    visual_search_recommend,
    process_and_generate_diagnostics,
    extract_dominant_colors,
    generate_keypoint_match_visual
)

app = Flask(__name__)
app.secret_key = "secret123"

UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

@app.route('/')
def home():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products")
    products = cursor.fetchall()
    conn.close()
    return render_template('index.html', products=products)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['username']
        password = request.form['password']

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email=? OR username=?", (email, email))
        user = cursor.fetchone()
        conn.close()

        if user and str(user['password']) == str(password):
            session['user_id'] = user['id']
            session['role'] = user['role']
            session['user_name'] = user['first_name']
            if user['role'] == 'admin':
                return redirect(url_for('admin'))
            return redirect(url_for('dashboard'))
        return "Invalid Credentials"
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        d = request.form
        if d['password'] != d['confirm_password']:
            return "Password mismatch"
        hashed = d['password']
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO users (first_name,last_name,phone,email,security_question,security_answer,username,password,role) VALUES(?,?,?,?,?,?,?,?,'user')",
            (d['first_name'], d['last_name'], d['phone'], d['email'], d['security_question'], d['security_answer'], d['email'], hashed)
        )
        conn.commit()
        conn.close()
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    cat = request.args.get('category')
    search = request.args.get('search')
    conn = get_connection()
    cursor = conn.cursor()
    if search:
        cursor.execute("SELECT * FROM products WHERE name LIKE ?", ('%' + search + '%',))
    elif cat:
        cursor.execute("SELECT * FROM products WHERE category=?", (cat,))
    else:
        cursor.execute("SELECT * FROM products")
    products = cursor.fetchall()
    cursor.execute("SELECT DISTINCT category FROM products")
    categories = cursor.fetchall()
    conn.close()

    personal_recommendations = svd_collaborative_recommendations(session['user_id'])
    if not personal_recommendations:
        personal_recommendations = recommend_for_user(session['user_id'])

    return render_template(
        'dashboard.html',
        products=products,
        categories=categories,
        personal_recommendations=personal_recommendations
    )

@app.route('/recommend', methods=['POST'])
def recommend_route():
    p_id = request.form.get('product')
    uid = session.get('user_id')
    results = hybrid_recommend(p_id, user_id=uid)
    basket_recs = get_basket_recommendations(p_id)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM products WHERE id=?", (p_id,))
    p_res = cursor.fetchone()
    p_name = p_res['name'] if p_res else "Product"

    if uid:
        cursor.execute(
            "INSERT INTO user_activity (user_id, product_id, action_type) VALUES (?,?,?)",
            (uid, p_id, 'recommendation')
        )
        conn.commit()
    conn.close()

    return render_template(
        'result.html',
        recommendations=results,
        content_based=results,
        basket_recommendations=basket_recs,
        product=p_name,
        product_name=p_name
    )

@app.route('/visual_search', methods=['POST'])
def visual_search():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    if 'image_file' not in request.files:
        return redirect(url_for('dashboard'))
    file = request.files['image_file']
    if file.filename == '':
        return redirect(url_for('dashboard'))

    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    mask_img, edge_img, bbox_img, cv_metrics = process_and_generate_diagnostics(filepath, app.config['UPLOAD_FOLDER'])
    dominant_colors = extract_dominant_colors(filepath, k=3)

    prod_images_dir = os.path.join(app.root_path, 'static', 'product_images')
    visual_matches = visual_search_recommend(filepath, prod_images_dir, top_n=4, threshold=20.0)

    match_visual_img = None
    if visual_matches:
        top_prod_img = os.path.join(prod_images_dir, visual_matches[0]['image'])
        match_visual_img = generate_keypoint_match_visual(filepath, top_prod_img, app.config['UPLOAD_FOLDER'])

    return render_template(
        'result.html',
        content_based=visual_matches,
        product_name=f"Visual Query: {filename}",
        is_visual=True,
        uploaded_image=filename,
        mask_image=mask_img,
        edge_image=edge_img,
        bbox_image=bbox_img,
        cv_metrics=cv_metrics,
        dominant_colors=dominant_colors,
        match_visual=match_visual_img
    )

@app.route('/add_review', methods=['POST'])
def add_review():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    p_id = request.form['product_id']
    rating = request.form['rating']
    review = request.form['review']
    sentiment = analyze_sentiment(review)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO product_reviews (user_id, product_id, rating, review, sentiment) VALUES (?,?,?,?,?)",
        (session['user_id'], p_id, rating, review, sentiment)
    )
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard'))

@app.route('/admin')
def admin():
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT products.name, COUNT(user_activity.id) AS total FROM user_activity JOIN products ON products.id = user_activity.product_id GROUP BY products.name ORDER BY total DESC LIMIT 5"
    )
    analytics = cursor.fetchall()

    try:
        cursor.execute("SELECT sentiment, COUNT(id) as count FROM product_reviews GROUP BY sentiment")
        sentiment_analytics = cursor.fetchall()
    except:
        sentiment_analytics = []

    cursor.execute("SELECT * FROM products ORDER BY id DESC")
    products = cursor.fetchall()
    conn.close()

    metrics = get_evaluation_metrics(k=4)
    user_segments = get_user_segmentation()

    return render_template(
        'admin/admin_dashboard.html',
        products=products,
        analytics=analytics,
        sentiment_analytics=sentiment_analytics,
        metrics=metrics,
        user_segments=user_segments
    )

@app.route('/admin/add', methods=['GET', 'POST'])
def add_product():
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    if request.method == 'POST':
        name = request.form['name']
        cat = request.form['category']
        desc = request.form['description']
        img = request.form['image']

        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO products (name, category, description, image) VALUES (?, ?, ?, ?)",
                (name, cat, desc, img)
            )
            conn.commit()
            conn.close()
            return redirect(url_for('admin'))
        except Exception as e:
            return f"Error: {e}"

    return render_template('admin/add_product.html')

@app.route('/admin/delete/<int:id>')
def delete_product(id):
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM products WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)