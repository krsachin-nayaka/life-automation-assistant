# # # app.py
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, Response
from flask_cors import CORS
from flask_mail import Mail, Message
import sqlite3
import requests
from bs4 import BeautifulSoup
import schedule
import threading
import time
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
import json
import os
import re
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'life-automation-secret-key-2024'
CORS(app)

# Email configuration
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'your-email@gmail.com'  # CHANGE THIS
app.config['MAIL_PASSWORD'] = 'your-app-password'  # CHANGE THIS
app.config['MAIL_DEFAULT_SENDER'] = 'your-email@gmail.com'  # CHANGE THIS

mail = Mail(app)


# Database setup
def init_db():
    conn = sqlite3.connect('life_assistant.db')
    cursor = conn.cursor()

    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Price tracker table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS price_tracker (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            url TEXT NOT NULL,
            current_price REAL,
            target_price REAL,
            last_price REAL,
            last_checked TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Health tracker table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS health_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            steps INTEGER DEFAULT 0,
            water_glasses INTEGER DEFAULT 0,
            sleep_hours REAL DEFAULT 0,
            calories INTEGER DEFAULT 0,
            mood TEXT DEFAULT 'Neutral',
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Coding tracker table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS coding_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            platform TEXT NOT NULL,
            problem_name TEXT NOT NULL,
            topic TEXT NOT NULL,
            time_spent_minutes INTEGER DEFAULT 0,
            difficulty TEXT DEFAULT 'Easy',
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # Tasks table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            deadline TEXT,
            priority TEXT DEFAULT 'Medium',
            status TEXT DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # User settings table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_settings (
            user_id INTEGER PRIMARY KEY,
            email_notifications BOOLEAN DEFAULT 1,
            price_check_frequency TEXT DEFAULT 'daily',
            theme TEXT DEFAULT 'light',
            daily_reminder_time TIME DEFAULT '09:00',
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    conn.commit()
    conn.close()
    print("✅ Database initialized successfully!")


# Initialize database
init_db()


class DatabaseManager:
    def __init__(self):
        self.db_name = 'life_assistant.db'

    def get_db_connection(self):
        conn = sqlite3.connect(self.db_name)
        conn.row_factory = sqlite3.Row
        return conn

    def execute_query(self, query, params=()):
        conn = self.get_db_connection()
        cursor = conn.cursor()
        cursor.execute(query, params)
        conn.commit()
        conn.close()

    def fetch_all(self, query, params=()):
        conn = self.get_db_connection()
        cursor = conn.cursor()
        cursor.execute(query, params)
        results = cursor.fetchall()
        conn.close()
        return [dict(row) for row in results] if results else []

    def fetch_one(self, query, params=()):
        conn = self.get_db_connection()
        cursor = conn.cursor()
        cursor.execute(query, params)
        result = cursor.fetchone()
        conn.close()
        return dict(result) if result else None


# Create database manager instance
db_manager = DatabaseManager()


# Email notification functions
def send_price_alert_email(user_email, product_name, current_price, target_price, product_url):
    """Send email when price drops below target"""
    try:
        subject = f"🎉 Price Alert for {product_name}!"

        savings = target_price - current_price

        msg = Message(
            subject=subject,
            recipients=[user_email],
            html=f"""
            <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
                <div style="background: linear-gradient(135deg, #667eea, #764ba2); padding: 20px; text-align: center; color: white;">
                    <h1>🎊 Price Drop Alert!</h1>
                </div>

                <div style="padding: 20px;">
                    <h3>Great News! The price for <strong>{product_name}</strong> has dropped!</h3>

                    <div style="background: #f8f9fa; padding: 15px; border-radius: 8px; margin: 20px 0; border-left: 4px solid #667eea;">
                        <p style="margin: 5px 0;"><strong>🎯 Your Target Price:</strong> ₹{target_price}</p>
                        <p style="margin: 5px 0;"><strong>💰 Current Price:</strong> ₹{current_price}</p>
                        <p style="margin: 5px 0; color: #27ae60;"><strong>💵 You Save:</strong> ₹{savings}</p>
                    </div>

                    <div style="text-align: center; margin: 25px 0;">
                        <a href="{product_url}" style="background: #667eea; color: white; padding: 12px 30px;
                            text-decoration: none; border-radius: 5px; font-size: 16px; font-weight: bold; display: inline-block;">
                            🛒 Buy Now & Save ₹{savings}
                        </a>
                    </div>

                    <p style="color: #666; font-size: 14px;">
                        This alert was sent by your Life Automation Assistant.
                        <a href="http://localhost:5000/dashboard" style="color: #667eea;">Manage your price alerts</a>
                    </p>
                </div>

                <div style="background: #f5f6fa; padding: 15px; text-align: center; color: #666; font-size: 12px;">
                    <p>Life Automation Assistant 🤖</p>
                </div>
            </div>
            """
        )
        mail.send(msg)
        print(f"✅ Price alert email sent to {user_email}")
        return True
    except Exception as e:
        print(f"❌ Error sending price alert email: {e}")
        return False


def send_daily_reminder_email(user_email, pending_tasks, health_reminder=False):
    """Send daily reminder email"""
    try:
        subject = "📋 Your Daily Reminder - Life Automation Assistant"

        tasks_html = ""
        if pending_tasks:
            tasks_html = """
            <div style="background: #fff3cd; padding: 15px; border-radius: 8px; margin: 15px 0; border-left: 4px solid #ffc107;">
                <h4 style="margin-top: 0; color: #856404;">📝 Pending Tasks ({count}):</h4>
                <ul style="margin: 10px 0; padding-left: 20px;">
            """.format(count=len(pending_tasks))

            for task in pending_tasks[:5]:
                deadline = task['deadline'] if task['deadline'] else 'No deadline'
                priority_color = {
                    'High': '#e74c3c',
                    'Medium': '#f39c12',
                    'Low': '#27ae60'
                }.get(task['priority'], '#666')

                tasks_html += f"""
                    <li style="margin: 8px 0;">
                        <strong>{task['title']}</strong>
                        <br>
                        <span style="color: {priority_color}; font-size: 12px;">
                            ⏰ {deadline} • {task['priority']} Priority
                        </span>
                    </li>
                """
            tasks_html += "</ul></div>"
        else:
            tasks_html = """
            <div style="background: #d4edda; padding: 15px; border-radius: 8px; margin: 15px 0; border-left: 4px solid #28a745;">
                <p style="margin: 0; color: #155724;">🎉 No pending tasks! Great job!</p>
            </div>
            """

        health_html = """
        <div style="background: #d1ecf1; padding: 15px; border-radius: 8px; margin: 15px 0; border-left: 4px solid #17a2b8;">
            <p style="margin: 0; color: #0c5460;">💡 Don't forget to log today's health data!</p>
        </div>
        """ if health_reminder else ""

        msg = Message(
            subject=subject,
            recipients=[user_email],
            html=f"""
            <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
                <div style="background: linear-gradient(135deg, #667eea, #764ba2); padding: 20px; text-align: center; color: white;">
                    <h1>🌞 Good Morning!</h1>
                    <p>Your daily update from Life Automation Assistant</p>
                </div>

                <div style="padding: 20px;">
                    {tasks_html}
                    {health_html}

                    <div style="background: #e8f4fd; padding: 15px; border-radius: 8px; margin: 20px 0; text-align: center;">
                        <p style="margin: 0 0 10px 0;"><strong>Quick Links:</strong></p>
                        <a href="http://localhost:5000/dashboard" style="color: #667eea; margin: 0 10px; text-decoration: none;">📊 Dashboard</a>
                        <a href="http://localhost:5000/dashboard#tasks" style="color: #667eea; margin: 0 10px; text-decoration: none;">✅ Tasks</a>
                        <a href="http://localhost:5000/dashboard#health" style="color: #667eea; margin: 0 10px; text-decoration: none;">❤️ Health</a>
                        <a href="http://localhost:5000/dashboard#coding" style="color: #667eea; margin: 0 10px; text-decoration: none;">💻 Coding</a>
                    </div>
                </div>

                <div style="background: #f5f6fa; padding: 15px; text-align: center; color: #666; font-size: 12px;">
                    <p>Have a productive day!<br>Life Automation Assistant 🤖</p>
                </div>
            </div>
            """
        )
        mail.send(msg)
        print(f"✅ Daily reminder sent to {user_email}")
        return True
    except Exception as e:
        print(f"❌ Error sending reminder email: {e}")
        return False


def send_task_completion_email(user_email, task_title):
    """Send email when task is completed"""
    try:
        subject = f"✅ Task Completed: {task_title}"

        msg = Message(
            subject=subject,
            recipients=[user_email],
            html=f"""
            <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
                <div style="background: linear-gradient(135deg, #27ae60, #2ecc71); padding: 20px; text-align: center; color: white;">
                    <h1>🎉 Task Completed!</h1>
                </div>

                <div style="padding: 20px; text-align: center;">
                    <div style="background: #d4edda; padding: 20px; border-radius: 50%; width: 80px; height: 80px; margin: 0 auto 20px; display: flex; align-items: center; justify-content: center;">
                        <span style="font-size: 36px;">✅</span>
                    </div>

                    <h3>Great job completing:</h3>
                    <p style="font-size: 18px; background: #f8f9fa; padding: 15px; border-radius: 8px; display: inline-block;">
                        <strong>{task_title}</strong>
                    </p>

                    <p style="margin-top: 25px; color: #666;">
                        Keep up the great work! 🚀
                    </p>
                </div>

                <div style="background: #f5f6fa; padding: 15px; text-align: center; color: #666; font-size: 12px;">
                    <p>Life Automation Assistant 🤖</p>
                </div>
            </div>
            """
        )
        mail.send(msg)
        print(f"✅ Task completion email sent to {user_email}")
        return True
    except Exception as e:
        print(f"❌ Error sending task completion email: {e}")
        return False


class PriceTracker:
    def __init__(self, db_manager):
        self.db = db_manager
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

    def check_price(self, url):
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            soup = BeautifulSoup(response.content, 'html.parser')

            # Amazon price detection
            if 'amazon' in url:
                # Try multiple selectors for Amazon
                price_selectors = [
                    'span.a-price-whole',
                    'span.a-offscreen',
                    '.a-price .a-offscreen',
                    '#priceblock_dealprice',
                    '#priceblock_ourprice'
                ]

                for selector in price_selectors:
                    price_element = soup.select_one(selector)
                    if price_element:
                        price_text = price_element.get_text()
                        # Extract numbers from price text
                        price_match = re.search(r'[\d,]+\.?\d*', price_text)
                        if price_match:
                            price = float(price_match.group().replace(',', ''))
                            print(f"✅ Found price for Amazon: ₹{price}")
                            return price

            # Flipkart price detection
            elif 'flipkart' in url:
                price_element = soup.select_one('div._30jeq3')
                if price_element:
                    price_text = price_element.get_text()
                    price_match = re.search(r'[\d,]+', price_text)
                    if price_match:
                        price = float(price_match.group().replace(',', ''))
                        print(f"✅ Found price for Flipkart: ₹{price}")
                        return price

            print(f"❌ Could not find price for: {url}")
            return None

        except Exception as e:
            print(f"❌ Price check error for {url}: {e}")
            return None

    def track_prices_for_user(self, user_id):
        products = self.db.fetch_all(
            "SELECT * FROM price_tracker WHERE user_id = ?", (user_id,)
        )

        # Get user email and settings
        user = self.db.fetch_one(
            "SELECT u.email, us.email_notifications FROM users u LEFT JOIN user_settings us ON u.id = us.user_id WHERE u.id = ?",
            (user_id,)
        )
        user_email = user['email'] if user else None
        email_enabled = user['email_notifications'] if user and user['email_notifications'] is not None else True

        results = []
        for product in products:
            current_price = self.check_price(product['url'])
            if current_price is not None:
                # Update price in database
                self.db.execute_query(
                    "UPDATE price_tracker SET last_price = current_price, current_price = ?, last_checked = datetime('now') WHERE id = ?",
                    (current_price, product['id'])
                )

                # Check if price dropped below target
                if product['target_price'] and current_price <= product['target_price']:
                    # Send email alert if enabled
                    if user_email and email_enabled:
                        send_price_alert_email(
                            user_email,
                            product['product_name'],
                            current_price,
                            product['target_price'],
                            product['url']
                        )

                    results.append({
                        'product_name': product['product_name'],
                        'current_price': current_price,
                        'target_price': product['target_price'],
                        'alert': True
                    })
                else:
                    results.append({
                        'product_name': product['product_name'],
                        'current_price': current_price,
                        'last_price': product['current_price'],
                        'alert': False
                    })
            else:
                results.append({
                    'product_name': product['product_name'],
                    'current_price': None,
                    'error': 'Could not fetch price'
                })

        return results


class BackgroundScheduler:
    def __init__(self, db_manager):
        self.db = db_manager
        self.price_tracker = PriceTracker(db_manager)
        self.running = False

    def start(self):
        self.running = True
        thread = threading.Thread(target=self._run_scheduler)
        thread.daemon = True
        thread.start()
        print("✅ Background scheduler started")

    def _run_scheduler(self):
        while self.running:
            try:
                schedule.run_pending()
                time.sleep(1)
            except Exception as e:
                print(f"Scheduler error: {e}")

    def schedule_price_checks(self):
        schedule.every(1).hours.do(self._check_all_prices)
        print("✅ Price checks scheduled every hour")

    def _check_all_prices(self):
        print("🔄 Running scheduled price checks...")
        users = self.db.fetch_all("SELECT id FROM users")
        for user in users:
            self.price_tracker.track_prices_for_user(user['id'])


def send_daily_reminders():
    """Send daily reminder emails to all users"""
    try:
        users = db_manager.fetch_all("""
            SELECT u.id, u.email, us.email_notifications
            FROM users u
            LEFT JOIN user_settings us ON u.id = us.user_id
        """)

        for user in users:
            # Check if email notifications are enabled
            email_enabled = user['email_notifications'] if user['email_notifications'] is not None else True

            if not email_enabled:
                continue

            # Get pending tasks
            pending_tasks = db_manager.fetch_all(
                "SELECT title, deadline, priority FROM tasks WHERE user_id = ? AND status = 'Pending' ORDER BY deadline LIMIT 5",
                (user['id'],)
            )

            # Check if health data logged today
            today_health = db_manager.fetch_one(
                "SELECT id FROM health_data WHERE user_id = ? AND date = ?",
                (user['id'], datetime.now().strftime('%Y-%m-%d'))
            )
            health_reminder = today_health is None

            # Send reminder email if there are pending tasks or health reminder
            if pending_tasks or health_reminder:
                send_daily_reminder_email(user['email'], pending_tasks, health_reminder)

        print("✅ Daily reminders sent successfully")
    except Exception as e:
        print(f"❌ Error sending daily reminders: {e}")


# Initialize components
db_manager = DatabaseManager()
price_tracker = PriceTracker(db_manager)
scheduler = BackgroundScheduler(db_manager)
scheduler.schedule_price_checks()

# Schedule daily reminders at 9 AM
schedule.every().day.at("09:00").do(send_daily_reminders)

scheduler.start()


def setup_demo_data(user_id):
    """Add demo data for new users"""
    print(f"🔄 Setting up demo data for user {user_id}")

    try:
        # Create user settings
        db_manager.execute_query(
            "INSERT OR IGNORE INTO user_settings (user_id) VALUES (?)",
            (user_id,)
        )

        # Demo health data
        for i in range(7):
            date = (datetime.now() - timedelta(days=6 - i)).strftime('%Y-%m-%d')
            db_manager.execute_query('''
                INSERT OR IGNORE INTO health_data
                (user_id, date, steps, water_glasses, sleep_hours, calories, mood)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, date, 7500 + i * 300, 6 + (i % 3), 7.0 + (i * 0.2), 2100 + (i * 50), 'Good'))

        # Demo coding problems
        topics = ['Arrays', 'Strings', 'Dynamic Programming', 'Graphs', 'Trees']
        for i in range(12):
            date = (datetime.now() - timedelta(days=i % 5)).strftime('%Y-%m-%d')
            db_manager.execute_query('''
                INSERT INTO coding_progress
                (user_id, date, platform, problem_name, topic, time_spent_minutes, difficulty)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, date, 'LeetCode', f'Problem {i + 1}', topics[i % len(topics)],
                  25 + (i * 3), ['Easy', 'Medium', 'Hard'][i % 3]))

        # Demo tasks
        tasks_data = [
            ('Complete Math Assignment', 'Chapter 5 problems', 2, 'High'),
            ('Read Research Paper', 'AI in healthcare', 5, 'Medium'),
            ('Prepare Presentation', 'Team meeting slides', 3, 'High'),
            ('Buy Groceries', 'Weekly shopping', 1, 'Low')
        ]

        for title, desc, days, priority in tasks_data:
            deadline = (datetime.now() + timedelta(days=days)).strftime('%Y-%m-%d')
            db_manager.execute_query('''
                INSERT INTO tasks (user_id, title, description, deadline, priority)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, title, desc, deadline, priority))

        # Demo price tracker
        db_manager.execute_query('''
            INSERT INTO price_tracker (user_id, product_name, url, target_price)
            VALUES (?, ?, ?, ?)
        ''', (user_id, 'Wireless Headphones', 'https://www.amazon.com/dp/B074C5S8K7', 2500))

        db_manager.execute_query('''
            INSERT INTO price_tracker (user_id, product_name, url, target_price)
            VALUES (?, ?, ?, ?)
        ''', (user_id, 'Smart Watch', 'https://www.flipkart.com/smart-watch', 5000))

        print("✅ Demo data added successfully!")

    except Exception as e:
        print(f"❌ Error setting up demo data: {e}")


# Authentication routes
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect('/dashboard')
    return render_template('index.html')


@app.route('/register', methods=['POST'])
def register():
    try:
        data = request.get_json()
        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        password = data.get('password', '').strip()

        if not username or not email or not password:
            return jsonify({'error': 'All fields are required'}), 400

        if len(password) < 6:
            return jsonify({'error': 'Password must be at least 6 characters'}), 400

        password_hash = generate_password_hash(password)

        # Insert user
        db_manager.execute_query(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, password_hash)
        )

        # Get user ID and setup demo data
        user = db_manager.fetch_one("SELECT id FROM users WHERE username = ?", (username,))
        if user:
            setup_demo_data(user['id'])
            return jsonify({'message': 'User created successfully'}), 201

    except sqlite3.IntegrityError:
        return jsonify({'error': 'Username or email already exists'}), 400
    except Exception as e:
        return jsonify({'error': f'Registration failed: {str(e)}'}), 500


@app.route('/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        username = data.get('username', '').strip()
        password = data.get('password', '').strip()

        user = db_manager.fetch_one("SELECT * FROM users WHERE username = ?", (username,))

        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            return jsonify({
                'message': 'Login successful',
                'user': {'id': user['id'], 'username': user['username']}
            })
        else:
            return jsonify({'error': 'Invalid credentials'}), 401

    except Exception as e:
        return jsonify({'error': f'Login failed: {str(e)}'}), 500


@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')


@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/')
    return render_template('dashboard.html')


# API Routes
@app.route('/api/price-tracker/products')
def get_products():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    products = db_manager.fetch_all(
        "SELECT * FROM price_tracker WHERE user_id = ? ORDER BY last_checked DESC",
        (session['user_id'],)
    )
    return jsonify(products)


@app.route('/api/health/data')
def get_health_data():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    data = db_manager.fetch_one(
        "SELECT * FROM health_data WHERE user_id = ? AND date = ?",
        (session['user_id'], date)
    )
    return jsonify(data or {})


@app.route('/api/health/summary')
def get_health_summary():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    end_date = datetime.now()
    start_date = end_date - timedelta(days=6)
    data = db_manager.fetch_all('''
        SELECT date, steps, water_glasses, sleep_hours, calories, mood
        FROM health_data
        WHERE user_id = ? AND date BETWEEN ? AND ?
        ORDER BY date
    ''', (session['user_id'], start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d')))
    return jsonify(data)


@app.route('/api/coding/stats')
def get_coding_stats():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    stats = db_manager.fetch_one('''
        SELECT COUNT(*) as total_problems,
               SUM(time_spent_minutes) as total_time,
               AVG(time_spent_minutes) as avg_time
        FROM coding_progress WHERE user_id = ?
    ''', (session['user_id'],))

    topics = db_manager.fetch_all('''
        SELECT topic, COUNT(*) as count
        FROM coding_progress
        WHERE user_id = ?
        GROUP BY topic
        ORDER BY count DESC
    ''', (session['user_id'],))

    return jsonify({
        'overview': stats or {'total_problems': 0, 'total_time': 0, 'avg_time': 0},
        'topics': topics
    })


@app.route('/api/tasks')
def get_tasks():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    status = request.args.get('status', 'Pending')
    tasks = db_manager.fetch_all(
        "SELECT * FROM tasks WHERE user_id = ? AND status = ? ORDER BY deadline",
        (session['user_id'], status)
    )
    return jsonify(tasks)


@app.route('/api/dashboard/summary')
def get_dashboard_summary():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    user_id = session['user_id']

    # Get counts for each module
    products_count = db_manager.fetch_one(
        "SELECT COUNT(*) as count FROM price_tracker WHERE user_id = ?",
        (user_id,)
    )['count']

    today_health = db_manager.fetch_one(
        "SELECT * FROM health_data WHERE user_id = ? AND date = ?",
        (user_id, datetime.now().strftime('%Y-%m-%d'))
    ) or {}

    coding_stats = db_manager.fetch_one(
        "SELECT COUNT(*) as count FROM coding_progress WHERE user_id = ?",
        (user_id,)
    )

    pending_tasks = db_manager.fetch_one(
        "SELECT COUNT(*) as count FROM tasks WHERE user_id = ? AND status = 'Pending'",
        (user_id,)
    )['count']

    return jsonify({
        'price_tracker': products_count,
        'health_today': today_health,
        'coding_problems': coding_stats['count'] if coding_stats else 0,
        'pending_tasks': pending_tasks
    })


# Data addition routes
@app.route('/api/price-tracker/products', methods=['POST'])
def add_product():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    data = request.get_json()
    product_name = data.get('product_name')
    url = data.get('url')
    target_price = data.get('target_price')

    if not product_name or not url:
        return jsonify({'error': 'Product name and URL are required'}), 400

    try:
        db_manager.execute_query(
            "INSERT INTO price_tracker (user_id, product_name, url, target_price) VALUES (?, ?, ?, ?)",
            (session['user_id'], product_name, url, target_price)
        )
        return jsonify({'message': 'Product added successfully!'})
    except Exception as e:
        return jsonify({'error': 'Failed to add product'}), 500


@app.route('/api/health/data', methods=['POST'])
def add_health_data():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    data = request.get_json()
    date = data.get('date', datetime.now().strftime('%Y-%m-%d'))
    steps = data.get('steps', 0)
    water_glasses = data.get('water_glasses', 0)
    sleep_hours = data.get('sleep_hours', 0)
    calories = data.get('calories', 0)
    mood = data.get('mood', 'Neutral')

    try:
        # Check if entry exists
        existing = db_manager.fetch_one(
            "SELECT id FROM health_data WHERE user_id = ? AND date = ?",
            (session['user_id'], date)
        )

        if existing:
            db_manager.execute_query('''
                UPDATE health_data SET steps=?, water_glasses=?, sleep_hours=?, calories=?, mood=?
                WHERE user_id=? AND date=?
            ''', (steps, water_glasses, sleep_hours, calories, mood, session['user_id'], date))
        else:
            db_manager.execute_query('''
                INSERT INTO health_data (user_id, date, steps, water_glasses, sleep_hours, calories, mood)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (session['user_id'], date, steps, water_glasses, sleep_hours, calories, mood))

        return jsonify({'message': 'Health data saved successfully!'})
    except Exception as e:
        return jsonify({'error': 'Failed to save health data'}), 500


@app.route('/api/coding/problems', methods=['POST'])
def add_coding_problem():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    data = request.get_json()
    date = data.get('date', datetime.now().strftime('%Y-%m-%d'))
    platform = data.get('platform')
    problem_name = data.get('problem_name')
    topic = data.get('topic')
    time_spent = data.get('time_spent_minutes', 0)
    difficulty = data.get('difficulty', 'Easy')

    if not all([platform, problem_name, topic]):
        return jsonify({'error': 'Platform, problem name, and topic are required'}), 400

    try:
        db_manager.execute_query('''
            INSERT INTO coding_progress (user_id, date, platform, problem_name, topic, time_spent_minutes, difficulty)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (session['user_id'], date, platform, problem_name, topic, time_spent, difficulty))

        return jsonify({'message': 'Problem logged successfully!'})
    except Exception as e:
        return jsonify({'error': 'Failed to log problem'}), 500


@app.route('/api/tasks', methods=['POST'])
def add_task():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    data = request.get_json()
    title = data.get('title')
    description = data.get('description', '')
    deadline = data.get('deadline')
    priority = data.get('priority', 'Medium')

    if not title:
        return jsonify({'error': 'Task title is required'}), 400

    try:
        db_manager.execute_query('''
            INSERT INTO tasks (user_id, title, description, deadline, priority)
            VALUES (?, ?, ?, ?, ?)
        ''', (session['user_id'], title, description, deadline, priority))

        return jsonify({'message': 'Task added successfully!'})
    except Exception as e:
        return jsonify({'error': 'Failed to add task'}), 500


@app.route('/api/tasks/<int:task_id>/complete', methods=['POST'])
def complete_task(task_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    try:
        # Get task details before completing
        task = db_manager.fetch_one(
            "SELECT title FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, session['user_id'])
        )

        if not task:
            return jsonify({'error': 'Task not found'}), 404

        # Update task status
        db_manager.execute_query(
            "UPDATE tasks SET status='Done' WHERE id=? AND user_id=?",
            (task_id, session['user_id'])
        )

        # Get user email and settings
        user = db_manager.fetch_one(
            "SELECT u.email, us.email_notifications FROM users u LEFT JOIN user_settings us ON u.id = us.user_id WHERE u.id = ?",
            (session['user_id'],)
        )

        # Send completion email if enabled
        if user and user['email_notifications']:
            send_task_completion_email(user['email'], task['title'])

        return jsonify({'message': 'Task completed successfully!'})
    except Exception as e:
        return jsonify({'error': 'Failed to complete task'}), 500


@app.route('/api/price-tracker/products/<int:product_id>', methods=['DELETE'])
def delete_product_route(product_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    try:
        db_manager.execute_query(
            "DELETE FROM price_tracker WHERE id=? AND user_id=?",
            (product_id, session['user_id'])
        )
        return jsonify({'message': 'Product deleted successfully!'})
    except Exception as e:
        return jsonify({'error': 'Failed to delete product'}), 500


@app.route('/api/price-tracker/check-prices', methods=['POST'])
def check_prices_now():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    try:
        results = price_tracker.track_prices_for_user(session['user_id'])
        return jsonify(results)
    except Exception as e:
        return jsonify({'error': 'Failed to check prices'}), 500


# Email test route (remove in production)
@app.route('/test-email')
def test_email():
    """Test email functionality"""
    try:
        # Send test price alert
        send_price_alert_email(
            app.config['MAIL_USERNAME'],  # Send to yourself
            'Test Wireless Headphones',
            1999,
            2500,
            'https://www.amazon.com/dp/B074C5S8K7'
        )

        # Send test daily reminder
        test_tasks = [
            {'title': 'Test Task 1', 'deadline': '2024-12-25', 'priority': 'High'},
            {'title': 'Test Task 2', 'deadline': '2024-12-26', 'priority': 'Medium'}
        ]
        send_daily_reminder_email(app.config['MAIL_USERNAME'], test_tasks, True)

        return jsonify({'message': 'Test emails sent successfully! Check your inbox.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# Settings routes
@app.route('/api/settings', methods=['GET'])
def get_settings():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    settings = db_manager.fetch_one(
        "SELECT * FROM user_settings WHERE user_id = ?",
        (session['user_id'],)
    )
    return jsonify(settings or {})


@app.route('/api/settings', methods=['PUT'])
def update_settings():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    data = request.get_json()

    try:
        # Check if settings exist
        existing = db_manager.fetch_one(
            "SELECT user_id FROM user_settings WHERE user_id = ?",
            (session['user_id'],)
        )

        if existing:
            # Update existing settings
            db_manager.execute_query('''
                UPDATE user_settings
                SET email_notifications=?, price_check_frequency=?, theme=?, daily_reminder_time=?
                WHERE user_id=?
            ''', (
                data.get('email_notifications', True),
                data.get('price_check_frequency', 'daily'),
                data.get('theme', 'light'),
                data.get('daily_reminder_time', '09:00'),
                session['user_id']
            ))
        else:
            # Insert new settings
            db_manager.execute_query('''
                INSERT INTO user_settings
                (user_id, email_notifications, price_check_frequency, theme, daily_reminder_time)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                session['user_id'],
                data.get('email_notifications', True),
                data.get('price_check_frequency', 'daily'),
                data.get('theme', 'light'),
                data.get('daily_reminder_time', '09:00')
            ))

        return jsonify({'message': 'Settings updated successfully!'})
    except Exception as e:
        return jsonify({'error': 'Failed to update settings'}), 500


# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Endpoint not found'}), 404


@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500


if __name__ == '__main__':
    print("🚀 Starting Life Automation Assistant...")
    print("📊 Database initialized")
    print("📧 Email system ready")
    print("🔄 Background services started")
    print("🌐 Web server: http://localhost:5000")
    print("📧 Test emails: http://localhost:5000/test-email")
    print("👉 Register a new account to get started with demo data!")
    app.run(debug=True, host='0.0.0.0', port=5000, use_reloader=False)


#
# #2
# # app.py
# from flask import Flask, render_template, request, jsonify, session, redirect, url_for, Response
# from flask_cors import CORS
# from flask_mail import Mail, Message
# import sqlite3
# import requests
# from bs4 import BeautifulSoup
# import schedule
# import threading
# import time
# import smtplib
# from email.mime.text import MIMEText
# from email.mime.multipart import MIMEMultipart
# from datetime import datetime, timedelta
# import json
# import os
# import re
# from werkzeug.security import generate_password_hash, check_password_hash
#
# app = Flask(__name__)
# app.secret_key = 'life-automation-secret-key-2024'
# CORS(app)
#
# # Email configuration
# app.config['MAIL_SERVER'] = 'smtp.gmail.com'
# app.config['MAIL_PORT'] = 587
# app.config['MAIL_USE_TLS'] = True
# app.config['MAIL_USERNAME'] = 'your-email@gmail.com'  # CHANGE THIS
# app.config['MAIL_PASSWORD'] = 'your-app-password'  # CHANGE THIS
# app.config['MAIL_DEFAULT_SENDER'] = 'your-email@gmail.com'  # CHANGE THIS
#
# mail = Mail(app)
#
#
# # Database setup
# def init_db():
#     conn = sqlite3.connect('life_assistant.db')
#     cursor = conn.cursor()
#
#     # Users table
#     cursor.execute('''
#         CREATE TABLE IF NOT EXISTS users (
#             id INTEGER PRIMARY KEY AUTOINCREMENT,
#             username TEXT UNIQUE NOT NULL,
#             email TEXT UNIQUE NOT NULL,
#             password_hash TEXT NOT NULL,
#             created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
#         )
#     ''')
#
#     # Price tracker table
#     cursor.execute('''
#         CREATE TABLE IF NOT EXISTS price_tracker (
#             id INTEGER PRIMARY KEY AUTOINCREMENT,
#             user_id INTEGER NOT NULL,
#             product_name TEXT NOT NULL,
#             url TEXT NOT NULL,
#             current_price REAL,
#             target_price REAL,
#             last_price REAL,
#             last_checked TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
#             FOREIGN KEY (user_id) REFERENCES users (id)
#         )
#     ''')
#
#     # Health tracker table
#     cursor.execute('''
#         CREATE TABLE IF NOT EXISTS health_data (
#             id INTEGER PRIMARY KEY AUTOINCREMENT,
#             user_id INTEGER NOT NULL,
#             date TEXT NOT NULL,
#             steps INTEGER DEFAULT 0,
#             water_glasses INTEGER DEFAULT 0,
#             sleep_hours REAL DEFAULT 0,
#             calories INTEGER DEFAULT 0,
#             mood TEXT DEFAULT 'Neutral',
#             FOREIGN KEY (user_id) REFERENCES users (id)
#         )
#     ''')
#
#     # Coding tracker table
#     cursor.execute('''
#         CREATE TABLE IF NOT EXISTS coding_progress (
#             id INTEGER PRIMARY KEY AUTOINCREMENT,
#             user_id INTEGER NOT NULL,
#             date TEXT NOT NULL,
#             platform TEXT NOT NULL,
#             problem_name TEXT NOT NULL,
#             topic TEXT NOT NULL,
#             time_spent_minutes INTEGER DEFAULT 0,
#             difficulty TEXT DEFAULT 'Easy',
#             FOREIGN KEY (user_id) REFERENCES users (id)
#         )
#     ''')
#
#     # Tasks table
#     cursor.execute('''
#         CREATE TABLE IF NOT EXISTS tasks (
#             id INTEGER PRIMARY KEY AUTOINCREMENT,
#             user_id INTEGER NOT NULL,
#             title TEXT NOT NULL,
#             description TEXT,
#             deadline TEXT,
#             priority TEXT DEFAULT 'Medium',
#             status TEXT DEFAULT 'Pending',
#             created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
#             FOREIGN KEY (user_id) REFERENCES users (id)
#         )
#     ''')
#
#     # User settings table
#     cursor.execute('''
#         CREATE TABLE IF NOT EXISTS user_settings (
#             user_id INTEGER PRIMARY KEY,
#             email_notifications BOOLEAN DEFAULT 1,
#             price_check_frequency TEXT DEFAULT 'daily',
#             theme TEXT DEFAULT 'light',
#             daily_reminder_time TIME DEFAULT '09:00',
#             FOREIGN KEY (user_id) REFERENCES users (id)
#         )
#     ''')
#
#     conn.commit()
#     conn.close()
#     print("✅ Database initialized successfully!")
#
#
# # Initialize database
# init_db()
#
#
# class DatabaseManager:
#     def __init__(self):
#         self.db_name = 'life_assistant.db'
#
#     def get_db_connection(self):
#         conn = sqlite3.connect(self.db_name)
#         conn.row_factory = sqlite3.Row
#         return conn
#
#     def execute_query(self, query, params=()):
#         conn = self.get_db_connection()
#         cursor = conn.cursor()
#         cursor.execute(query, params)
#         conn.commit()
#         conn.close()
#
#     def fetch_all(self, query, params=()):
#         conn = self.get_db_connection()
#         cursor = conn.cursor()
#         cursor.execute(query, params)
#         results = cursor.fetchall()
#         conn.close()
#         return [dict(row) for row in results] if results else []
#
#     def fetch_one(self, query, params=()):
#         conn = self.get_db_connection()
#         cursor = conn.cursor()
#         cursor.execute(query, params)
#         result = cursor.fetchone()
#         conn.close()
#         return dict(result) if result else None
#
#
# # Create database manager instance
# db_manager = DatabaseManager()
#
#
# # Email notification functions
# def send_price_alert_email(user_email, product_name, current_price, target_price, product_url):
#     """Send email when price drops below target"""
#     try:
#         subject = f"🎉 Price Alert for {product_name}!"
#
#         savings = target_price - current_price
#
#         msg = Message(
#             subject=subject,
#             recipients=[user_email],
#             html=f"""
#             <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
#                 <div style="background: linear-gradient(135deg, #667eea, #764ba2); padding: 20px; text-align: center; color: white;">
#                     <h1>🎊 Price Drop Alert!</h1>
#                 </div>
#
#                 <div style="padding: 20px;">
#                     <h3>Great News! The price for <strong>{product_name}</strong> has dropped!</h3>
#
#                     <div style="background: #f8f9fa; padding: 15px; border-radius: 8px; margin: 20px 0; border-left: 4px solid #667eea;">
#                         <p style="margin: 5px 0;"><strong>🎯 Your Target Price:</strong> ₹{target_price}</p>
#                         <p style="margin: 5px 0;"><strong>💰 Current Price:</strong> ₹{current_price}</p>
#                         <p style="margin: 5px 0; color: #27ae60;"><strong>💵 You Save:</strong> ₹{savings}</p>
#                     </div>
#
#                     <div style="text-align: center; margin: 25px 0;">
#                         <a href="{product_url}" style="background: #667eea; color: white; padding: 12px 30px;
#                             text-decoration: none; border-radius: 5px; font-size: 16px; font-weight: bold; display: inline-block;">
#                             🛒 Buy Now & Save ₹{savings}
#                         </a>
#                     </div>
#
#                     <p style="color: #666; font-size: 14px;">
#                         This alert was sent by your Life Automation Assistant.
#                         <a href="http://localhost:5000/dashboard" style="color: #667eea;">Manage your price alerts</a>
#                     </p>
#                 </div>
#
#                 <div style="background: #f5f6fa; padding: 15px; text-align: center; color: #666; font-size: 12px;">
#                     <p>Life Automation Assistant 🤖</p>
#                 </div>
#             </div>
#             """
#         )
#         mail.send(msg)
#         print(f"✅ Price alert email sent to {user_email}")
#         return True
#     except Exception as e:
#         print(f"❌ Error sending price alert email: {e}")
#         return False
#
#
# def send_welcome_email(user_email, username):
#     """Send welcome email to new users"""
#     try:
#         subject = "🎉 Welcome to Life Automation Assistant!"
#
#         msg = Message(
#             subject=subject,
#             recipients=[user_email],
#             html=f"""
#             <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
#                 <div style="background: linear-gradient(135deg, #667eea, #764ba2); padding: 30px; text-align: center; color: white;">
#                     <h1>Welcome to Life Automation Assistant! 🤖</h1>
#                 </div>
#
#                 <div style="padding: 30px;">
#                     <h3>Hello {username}! 👋</h3>
#
#                     <p>We're excited to have you on board! Your Life Automation Assistant is ready to help you:</p>
#
#                     <div style="background: #f8f9fa; padding: 20px; border-radius: 10px; margin: 20px 0;">
#                         <h4 style="margin-top: 0; color: #667eea;">✨ What You Can Do:</h4>
#                         <ul style="line-height: 1.6;">
#                             <li>🛒 <strong>Track product prices</strong> and get alerts when they drop</li>
#                             <li>❤️ <strong>Monitor your health</strong> with daily metrics tracking</li>
#                             <li>💻 <strong>Log coding progress</strong> and track your skills</li>
#                             <li>📚 <strong>Manage tasks and deadlines</strong> efficiently</li>
#                         </ul>
#                     </div>
#
#                     <div style="text-align: center; margin: 30px 0;">
#                         <a href="http://localhost:5000/dashboard" style="background: #667eea; color: white; padding: 15px 35px;
#                             text-decoration: none; border-radius: 8px; font-size: 16px; font-weight: bold; display: inline-block;">
#                             🚀 Get Started
#                         </a>
#                     </div>
#
#                     <p style="color: #666; text-align: center;">
#                         Need help? Explore the dashboard to discover all features!
#                     </p>
#                 </div>
#
#                 <div style="background: #f5f6fa; padding: 20px; text-align: center; color: #666; font-size: 12px;">
#                     <p>Life Automation Assistant 🤖 - Making Life Easier</p>
#                 </div>
#             </div>
#             """
#         )
#         mail.send(msg)
#         print(f"✅ Welcome email sent to {user_email}")
#         return True
#     except Exception as e:
#         print(f"❌ Error sending welcome email: {e}")
#         return False
#
#
# # Background scheduler and other functions remain the same...
# # [Previous BackgroundScheduler, PriceTracker, and setup_demo_data functions here]
#
# # Initialize components
# db_manager = DatabaseManager()
# price_tracker = PriceTracker(db_manager)
# scheduler = BackgroundScheduler(db_manager)
# scheduler.schedule_price_checks()
# scheduler.start()
#
#
# # Authentication routes
# @app.route('/')
# def index():
#     if 'user_id' in session:
#         return redirect('/dashboard')
#     return render_template('index.html')
#
#
# @app.route('/login-page')
# def login_page():
#     if 'user_id' in session:
#         return redirect('/dashboard')
#     return render_template('login.html')
#
#
# @app.route('/register-page')
# def register_page():
#     if 'user_id' in session:
#         return redirect('/dashboard')
#     return render_template('register.html')
#
#
# @app.route('/register', methods=['POST'])
# def register():
#     try:
#         data = request.get_json()
#         username = data.get('username', '').strip()
#         email = data.get('email', '').strip()
#         password = data.get('password', '').strip()
#
#         if not username or not email or not password:
#             return jsonify({'error': 'All fields are required'}), 400
#
#         if len(password) < 6:
#             return jsonify({'error': 'Password must be at least 6 characters'}), 400
#
#         password_hash = generate_password_hash(password)
#
#         # Insert user
#         db_manager.execute_query(
#             "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
#             (username, email, password_hash)
#         )
#
#         # Get user ID and setup demo data
#         user = db_manager.fetch_one("SELECT id FROM users WHERE username = ?", (username,))
#         if user:
#             setup_demo_data(user['id'])
#
#             # Send welcome email
#             try:
#                 send_welcome_email(email, username)
#             except Exception as e:
#                 print(f"Note: Welcome email not sent: {e}")
#
#         return jsonify({'message': 'User created successfully'}), 201
#
#     except sqlite3.IntegrityError:
#         return jsonify({'error': 'Username or email already exists'}), 400
#     except Exception as e:
#         return jsonify({'error': f'Registration failed: {str(e)}'}), 500
#
#
# @app.route('/login', methods=['POST'])
# def login():
#     try:
#         data = request.get_json()
#         username = data.get('username', '').strip()
#         password = data.get('password', '').strip()
#
#         user = db_manager.fetch_one("SELECT * FROM users WHERE username = ?", (username,))
#
#         if user and check_password_hash(user['password_hash'], password):
#             session['user_id'] = user['id']
#             session['username'] = user['username']
#             session['email'] = user['email']
#             return jsonify({
#                 'message': 'Login successful',
#                 'user': {
#                     'id': user['id'],
#                     'username': user['username'],
#                     'email': user['email']
#                 }
#             })
#         else:
#             return jsonify({'error': 'Invalid credentials'}), 401
#
#     except Exception as e:
#         return jsonify({'error': f'Login failed: {str(e)}'}), 500
#
#
# @app.route('/logout')
# def logout():
#     session.clear()
#     return redirect('/')
#
#
# @app.route('/dashboard')
# def dashboard():
#     if 'user_id' not in session:
#         return redirect('/login-page')
#     return render_template('dashboard.html', username=session['username'])
#
#
# # API Routes (all the previous API routes remain the same)
# # [All your previous API routes here - /api/price-tracker/products, /api/health/data, etc.]
#
# # Error handlers
# @app.errorhandler(404)
# def not_found(error):
#     return jsonify({'error': 'Endpoint not found'}), 404
#
#
# @app.errorhandler(500)
# def internal_error(error):
#     return jsonify({'error': 'Internal server error'}), 500
#
#
# def setup_demo_data(user_id):
#     """Add demo data for new users"""
#     print(f"🔄 Setting up demo data for user {user_id}")
#
#     try:
#         # Create user settings
#         db_manager.execute_query(
#             "INSERT OR IGNORE INTO user_settings (user_id) VALUES (?)",
#             (user_id,)
#         )
#
#         # Demo health data for past week
#         for i in range(7):
#             date = (datetime.now() - timedelta(days=6 - i)).strftime('%Y-%m-%d')
#             db_manager.execute_query('''
#                 INSERT OR IGNORE INTO health_data
#                 (user_id, date, steps, water_glasses, sleep_hours, calories, mood)
#                 VALUES (?, ?, ?, ?, ?, ?, ?)
#             ''', (user_id, date, 7500 + i * 300, 6 + (i % 3), 7.0 + (i * 0.2), 2100 + (i * 50), 'Good'))
#
#         # Demo coding problems
#         topics = ['Arrays', 'Strings', 'Dynamic Programming', 'Graphs', 'Trees']
#         for i in range(12):
#             date = (datetime.now() - timedelta(days=i % 5)).strftime('%Y-%m-%d')
#             db_manager.execute_query('''
#                 INSERT INTO coding_progress
#                 (user_id, date, platform, problem_name, topic, time_spent_minutes, difficulty)
#                 VALUES (?, ?, ?, ?, ?, ?, ?)
#             ''', (user_id, date, 'LeetCode', f'Problem {i + 1}', topics[i % len(topics)],
#                   25 + (i * 3), ['Easy', 'Medium', 'Hard'][i % 3]))
#
#         # Demo tasks
#         tasks_data = [
#             ('Complete Math Assignment', 'Chapter 5 problems', 2, 'High'),
#             ('Read Research Paper', 'AI in healthcare', 5, 'Medium'),
#             ('Prepare Presentation', 'Team meeting slides', 3, 'High'),
#             ('Buy Groceries', 'Weekly shopping', 1, 'Low')
#         ]
#
#         for title, desc, days, priority in tasks_data:
#             deadline = (datetime.now() + timedelta(days=days)).strftime('%Y-%m-%d')
#             db_manager.execute_query('''
#                 INSERT INTO tasks (user_id, title, description, deadline, priority)
#                 VALUES (?, ?, ?, ?, ?)
#             ''', (user_id, title, desc, deadline, priority))
#
#         # Demo price tracker
#         db_manager.execute_query('''
#             INSERT INTO price_tracker (user_id, product_name, url, target_price)
#             VALUES (?, ?, ?, ?)
#         ''', (user_id, 'Wireless Headphones', 'https://www.amazon.com/dp/B074C5S8K7', 2500))
#
#         db_manager.execute_query('''
#             INSERT INTO price_tracker (user_id, product_name, url, target_price)
#             VALUES (?, ?, ?, ?)
#         ''', (user_id, 'Smart Watch', 'https://www.flipkart.com/smart-watch', 5000))
#
#         print("✅ Demo data added successfully!")
#
#     except Exception as e:
#         print(f"❌ Error setting up demo data: {e}")
#
#
# # Create demo user on startup
# def create_demo_user():
#     """Create demo user if doesn't exist"""
#     try:
#         # Check if demo user exists
#         demo_user = db_manager.fetch_one("SELECT id FROM users WHERE username = 'demo'")
#
#         if not demo_user:
#             password_hash = generate_password_hash('demo123')
#             db_manager.execute_query(
#                 "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
#                 ('demo', 'demo@example.com', password_hash)
#             )
#
#             # Get the new user ID and setup demo data
#             user = db_manager.fetch_one("SELECT id FROM users WHERE username = 'demo'")
#             if user:
#                 setup_demo_data(user['id'])
#                 print("✅ Demo user created: username='demo', password='demo123'")
#
#     except Exception as e:
#         print(f"❌ Error creating demo user: {e}")
#
#
# # Call this when starting the application
# create_demo_user()
#
# if __name__ == '__main__':
#     print("🚀 Starting Life Automation Assistant...")
#     print("📊 Database initialized")
#     print("📧 Email system ready")
#     print("🔄 Background services started")
#     print("🌐 Web server: http://localhost:5000")
#     print("🔐 Authentication system ready")
#     print("👉 Visit http://localhost:5000 to get started!")
#     app.run(debug=True, host='0.0.0.0', port=5000, use_reloader=False)