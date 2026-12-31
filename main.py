
import os
import json
import sqlite3
import secrets
import html
import http.cookies
import urllib.request
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie

# ==========================================
# SMART WATCH STORE
# ==========================================

HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", "8080"))

DB_FILE = "smart_watch.db"

ADMIN_PASSWORD = os.environ.get(
    "SMART_ADMIN_PASSWORD",
    "change-this-admin-password"
)

MERCHANT_ID = os.environ.get("ZARINPAL_MERCHANT_ID", "")
CALLBACK_URL = os.environ.get("SMART_CALLBACK_URL", "")

sessions = {}


def database():
    return sqlite3.connect(DB_FILE)


def setup_database():
    conn = database()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price INTEGER NOT NULL,
            description TEXT DEFAULT ''
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            total INTEGER NOT NULL,
            status TEXT DEFAULT 'pending',
            authority TEXT DEFAULT ''
        )
    """)

    conn.commit()
    conn.close()


def clean(value):
    return html.escape(str(value))


def payment_request(amount, description, email="", mobile=""):
    if not MERCHANT_ID or not CALLBACK_URL:
        raise ValueError("Payment gateway is not configured.")

    data = {
        "merchant_id": MERCHANT_ID,
        "amount": amount,
        "callback_url": CALLBACK_URL,
        "description": description,
        "metadata": {
            "mobile": mobile,
            "email": email
        }
    }

    request = urllib.request.Request(
        "https://api.zarinpal.com/pg/v4/payment/request.json",
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        result = json.loads(response.read().decode("utf-8"))

    if result.get("data", {}).get("code") == 100:
        return result["data"]["authority"]

    raise ValueError("Payment request failed.")


def payment_verify(amount, authority):
    data = {
        "merchant_id": MERCHANT_ID,
        "amount": amount,
        "authority": authority
    }

    request = urllib.request.Request(
        "https://api.zarinpal.com/pg/v4/payment/verify.json",
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        result = json.loads(response.read().decode("utf-8"))

    return result.get("data", {}).get("code") in (100, 101)


class StoreHandler(BaseHTTPRequestHandler):

    def get_session(self):
        cookie = SimpleCookie()
        cookie.load(self.headers.get("Cookie", ""))

        sid = None

        if "smart_session" in cookie:
            sid = cookie["smart_session"].value

        if not sid or sid not in sessions:
            sid = secrets.token_urlsafe(32)
            sessions[sid] = {
                "cart": {},
                "admin": False,
                "csrf": secrets.token_urlsafe(24),
                "lang": "fa"
            }

            self.new_sid = sid

        else:
            self.new_sid = None

        return sessions[sid]

    def send_page(self, content, status=200, head=False):
        body = content.encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))

        if self.new_sid:
            self.send_header(
                "Set-Cookie",
                "smart_session=" + self.new_sid +
                "; Path=/; HttpOnly; SameSite=Lax"
            )

        self.end_headers()

        if not head:
            self.wfile.write(body)

    def redirect(self, location):
        self.send_response(303)
        self.send_header("Location", location)

        if self.new_sid:
            self.send_header(
                "Set-Cookie",
                "smart_session=" + self.new_sid +
                "; Path=/; HttpOnly; SameSite=Lax"
            )

        self.end_headers()

    def page(self, title, body):
        lang = self.session.get("lang", "fa")
        direction = "rtl" if lang == "fa" else "ltr"

        return f"""
        <!DOCTYPE html>
        <html lang="{lang}" dir="{direction}">
        <head>
        <meta charset="UTF-8">
        <meta name="viewport"
              content="width=device-width, initial-scale=1.0">
        <title>{clean(title)} | SMART WATCH</title>

        <style>
        * {{
            box-sizing: border-box;
        }}

        body {{
            margin: 0;
            background: #080812;
            color: white;
            font-family: Tahoma, Arial, sans-serif;
        }}

        header {{
            background: #11111f;
            padding: 20px;
            border-bottom: 2px solid #873cff;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 15px;
        }}

        header h1 {{
            color: #bd80ff;
            margin: 0;
            text-shadow: 0 0 15px #9c45ff;
        }}

        nav {{
            display: flex;
            gap: 12px;
            flex-wrap: wrap;
        }}

        a {{
            color: #65dfff;
            text-decoration: none;
        }}

        nav a {{
            padding: 9px 12px;
            border-radius: 8px;
            background: #202035;
        }}

        nav a:hover {{
            background: #6934a9;
        }}

        main {{
            max-width: 1100px;
            margin: 35px auto;
            padding: 15px;
        }}

        .hero {{
            text-align: center;
            padding: 65px 15px;
            border: 1px solid #833dff;
            border-radius: 20px;
            background:
            radial-gradient(circle at top, #34205b, #101020 65%);
            box-shadow: 0 0 30px #5421a455;
        }}

        .hero h2 {{
            font-size: 35px;
            color: #d2a5ff;
        }}

        .products {{
            display: grid;
            grid-template-columns:
            repeat(auto-fit, minmax(230px, 1fr));
            gap: 20px;
        }}

        .card {{
            background: #151526;
            padding: 22px;
            border: 1px solid #57318b;
            border-radius: 15px;
            box-shadow: 0 0 15px #6d2fff22;
        }}

        .card h3 {{
            color: #c99aff;
        }}

        button {{
            background: linear-gradient(90deg, #7737e8, #168edb);
            color: white;
            border: 0;
            padding: 12px 20px;
            border-radius: 9px;
            cursor: pointer;
            font-size: 15px;
        }}

        button:hover {{
            box-shadow: 0 0 15px #9b56ff;
        }}

        input, textarea {{
            display: block;
            width: 100%;
            padding: 13px;
            margin: 12px 0;
            background: #202034;
            color: white;
            border: 1px solid #6342a0;
            border-radius: 8px;
        }}

        .price {{
            color: #54e5ff;
            font-size: 20px;
            font-weight: bold;
        }}

        .notice {{
            background: #1d1930;
            padding: 15px;
            border-radius: 10px;
            margin: 15px 0;
        }}

        footer {{
            text-align: center;
            padding: 30px;
            color: #999;
            border-top: 1px solid #333;
        }}

        @media(max-width:600px) {{
            header {{
                justify-content: center;
                text-align: center;
            }}

            .hero h2 {{
                font-size: 25px;
            }}
        }}
        </style>
        </head>

        <body>

        <header>
            <h1>SMART WATCH</h1>
            <nav>
                <a href="/">خانه</a>
                <a href="/shop">فروشگاه</a>
                <a href="/cart">سبد خرید</a>
                <a href="/admin">مدیریت</a>
                <a href="/language">FA / EN</a>
            </nav>
        </header>

        <main>
            {body}
        </main>

        <footer>
            SMART WATCH |
            Professional Smart Watch Store
            <br><br>
            Powered by Python
        </footer>

        </body>
        </html>
        """

    def send_message(self, message):
        self.send_page(
            self.page("Message", f"""
            <div class="hero">
                <h2>{clean(message)}</h2>
                <a href="/">بازگشت به خانه</a>
            </div>
            """)
        )

    def do_HEAD(self):
        self.session = self.get_session()
        self.send_page(
            self.page("SMART WATCH", "<h2>SMART WATCH</h2>"),
            head=True
        )

    def do_GET(self):
        self.session = self.get_session()

        path = urllib.parse.urlparse(self.path).path

        if path == "/language":
            self.session["lang"] = (
                "en" if self.session.get("lang") == "fa" else "fa"
            )
            self.redirect("/")

        elif path == "/":
            self.send_page(self.page("Home", """
            <section class="hero">
                <h2>SMART WATCH</h2>
                <h3>دنیای ساعت‌های هوشمند</h3>
                <p>
                تجربه‌ای حرفه‌ای از فروش ساعت‌های هوشمند
                </p>
                <a href="/shop">
                    <button>مشاهده فروشگاه</button>
                </a>
            </section>

            <h2>به فروشگاه ما خوش آمدید</h2>
            <p>
            محصولات را از فروشگاه مشاهده کنید.
            </p>
            """))

        elif path == "/shop":
            conn = database()
            products = conn.execute(
                "SELECT id, name, price, description FROM products"
            ).fetchall()
            conn.close()

            cards = ""

            for product in products:
                cards += f"""
                <div class="card">
                    <h3>{clean(product[1])}</h3>
                    <p>{clean(product[3])}</p>
                    <p class="price">
                        {product[2]:,} تومان
                    </p>

                    <form method="POST" action="/add">
                        <input type="hidden"
                        name="id" value="{product[0]}">

                        <input type="hidden"
                        name="csrf" value="{self.session['csrf']}">

                        <button>افزودن به سبد خرید</button>
                    </form>
                </div>
                """

            if not cards:
                cards = """
                <div class="notice">
                    هنوز محصولی اضافه نشده است.
                    مدیر فروشگاه می‌تواند از پنل مدیریت محصول اضافه کند.
                </div>
                """

            self.send_page(self.page("Shop", f"""
            <h2>فروشگاه SMART WATCH</h2>
            <div class="products">{cards}</div>
            """))

        elif path == "/cart":
            cart_html = ""
            total = 0

            conn = database()

            for pid, quantity in self.session["cart"].items():
                product = conn.execute(
                    "SELECT name, price FROM products WHERE id=?",
                    (pid,)
                ).fetchone()

                if product:
                    subtotal = product[1] * quantity
                    total += subtotal

                    cart_html += f"""
                    <div class="card">
                        <h3>{clean(product[0])}</h3>
                        <p>تعداد: {quantity}</p>
                        <p class="price">{subtotal:,} تومان</p>

                        <form method="POST" action="/remove">
                            <input type="hidden"
                            name="id" value="{pid}">
                            <input type="hidden"
                            name="csrf" value="{self.session['csrf']}">
                            <button>حذف از سبد</button>
                        </form>
                    </div>
                    """

            conn.close()

            if not cart_html:
                cart_html = "<p>سبد خرید خالی است.</p>"

            self.send_page(self.page("Cart", f"""
            <h2>سبد خرید</h2>
            {cart_html}
            <h2>مجموع: {total:,} تومان</h2>
            <a href="/checkout">
                <button>ادامه و ثبت سفارش</button>
            </a>
            """))

        elif path == "/checkout":
            if not self.session["cart"]:
                self.redirect("/cart")
                return

            self.send_page(self.page("Checkout", f"""
            <h2>ثبت سفارش</h2>

            <form method="POST" action="/checkout">
                <input name="customer"
                placeholder="نام و نام خانوادگی" required>

                <input name="phone"
                placeholder="شماره تماس" required>

                <textarea name="address"
                placeholder="آدرس کامل" required></textarea>

                <input type="hidden" name="csrf"
                value="{self.session['csrf']}">

                <button>ثبت سفارش و ادامه پرداخت</button>
            </form>
            """))

        elif path == "/admin":
            if not self.session["admin"]:
                self.send_page(self.page("Admin Login", f"""
                <h2>ورود مدیریت</h2>

                <form method="POST" action="/admin/login">
                    <input type="password"
                    name="password"
                    placeholder="رمز مدیریت" required>

                    <input type="hidden" name="csrf"
                    value="{self.session['csrf']}">

                    <button>ورود</button>
                </form>
                """))
                return

            conn = database()

            products = conn.execute(
                "SELECT id, name, price FROM products"
            ).fetchall()

            conn.close()

            rows = ""

            for product in products:
                rows += f"""
                <div class="card">
                    <h3>{clean(product[1])}</h3>
                    <p>{product[2]:,} تومان</p>

                    <form method="POST" action="/admin/delete">
                        <input type="hidden" name="id"
                        value="{product[0]}">

                        <input type="hidden" name="csrf"
                        value="{self.session['csrf']}">

                        <button>حذف محصول</button>
                    </form>
                </div>
                """

            self.send_page(self.page("Admin", f"""
            <h2>پنل مدیریت SMART WATCH</h2>

            <h3>افزودن محصول</h3>

            <form method="POST" action="/admin/add">
                <input name="name"
                placeholder="نام محصول" required>

                <input name="price" type="number"
                min="1" placeholder="قیمت به تومان" required>

                <textarea name="description"
                placeholder="توضیحات محصول"></textarea>

                <input type="hidden" name="csrf"
                value="{self.session['csrf']}">

                <button>افزودن محصول</button>
            </form>

            <h3>محصولات فعلی</h3>
            <div class="products">{rows}</div>

            <form method="POST" action="/admin/logout">
                <input type="hidden" name="csrf"
                value="{self.session['csrf']}">
                <button>خروج از مدیریت</button>
            </form>
            """))

        elif path == "/payment/callback":
            query = urllib.parse.parse_qs(
                urllib.parse.urlparse(self.path).query
            )

            authority = query.get("Authority", [""])[0]
            status = query.get("Status", [""])[0]

            conn = database()

            order = conn.execute(
                "SELECT id, total FROM orders WHERE authority=?",
                (authority,)
            ).fetchone()

            if not order:
                conn.close()
                self.send_message("سفارش پیدا نشد.")
                return

            if status != "OK":
                conn.execute(
                    "UPDATE orders SET status='cancelled' WHERE id=?",
                    (order[0],)
                )
                conn.commit()
                conn.close()
                self.send_message("پرداخت انجام نشد یا لغو شد.")
                return

            try:
                success = payment_verify(order[1], authority)
            except Exception:
                success = False

            if success:
                conn.execute(
                    "UPDATE orders SET status='paid' WHERE id=?",
                    (order[0],)
                )
                message = "پرداخت با موفقیت تأیید شد."
            else:
                message = "تأیید پرداخت ناموفق بود."

            conn.commit()
            conn.close()

            self.send_message(message)

        else:
            self.send_page(
                self.page("Not Found", "<h2>صفحه پیدا نشد.</h2>"),
                status=404
            )

    def read_form(self):
        length = int(self.headers.get("Content-Length", "0"))

        if length > 20000:
            raise ValueError("Form too large")

        raw = self.rfile.read(length).decode("utf-8")

        return urllib.parse.parse_qs(
            raw,
            keep_blank_values=True
        )

    def do_POST(self):
        self.session = self.get_session()

        path = urllib.parse.urlparse(self.path).path

        try:
            form = self.read_form()

            csrf = form.get("csrf", [""])[0]

            if not secrets.compare_digest(
                csrf, self.session["csrf"]
            ):
                self.send_message("درخواست نامعتبر است.")
                return

            if path == "/admin/login":
                password = form.get("password", [""])[0]

                if secrets.compare_digest(
                    password, ADMIN_PASSWORD
                ):
                    self.session["admin"] = True
                    self.redirect("/admin")
                else:
                    self.send_message("رمز مدیریت اشتباه است.")

            elif path == "/admin/logout":
                self.session["admin"] = False
                self.redirect("/admin")

            elif path == "/admin/add":
                if not self.session["admin"]:
                    self.send_message("دسترسی غیرمجاز.")
                    return

                name = form.get("name", [""])[0].strip()
                price_text = form.get("price", [""])[0]
                description = form.get("description", [""])[0]

                if not name or len(name) > 150:
                    self.send_message("نام محصول معتبر نیست.")
                    return

                try:
                    price = int(price_text)
                    if price < 1:
                        raise ValueError()
                except ValueError:
                    self.send_message("قیمت معتبر نیست.")
                    return

                conn = database()

                conn.execute(
                    "INSERT INTO products(name, price, description)"
                    " VALUES (?, ?, ?)",
                    (name, price, description[:1000])
                )

                conn.commit()
                conn.close()

                self.redirect("/admin")

            elif path == "/admin/delete":
                if not self.session["admin"]:
                    self.send_message("دسترسی غیرمجاز.")
                    return

                pid = int(form.get("id", ["0"])[0])

                conn = database()
                conn.execute(
                    "DELETE FROM products WHERE id=?", (pid,)
                )
                conn.commit()
                conn.close()

                self.redirect("/admin")

            elif path == "/add":
                pid = int(form.get("id", ["0"])[0])

                conn = database()
                exists = conn.execute(
                    "SELECT id FROM products WHERE id=?", (pid,)
                ).fetchone()
                conn.close()

                if exists:
                    cart = self.session["cart"]
                    cart[pid] = cart.get(pid, 0) + 1

                self.redirect("/cart")

            elif path == "/remove":
                pid = int(form.get("id", ["0"])[0])
                self.session["cart"].pop(pid, None)
                self.redirect("/cart")

            elif path == "/checkout":
                customer = form.get("customer", [""])[0].strip()
                phone = form.get("phone", [""])[0].strip()
                address = form.get("address", [""])[0].strip()

                if not customer or not phone or not address:
                    self.send_message("اطلاعات سفارش کامل نیست.")
                    return

                conn = database()
                total = 0

                for pid, quantity in self.session["cart"].items():
                    product = conn.execute(
                        "SELECT price FROM products WHERE id=?",
                        (pid,)
                    ).fetchone()

                    if product:
                        total += product[0] * quantity

                if total <= 0:
                    conn.close()
                    self.send_message("سبد خرید معتبر نیست.")
                    return

                cursor = conn.execute(
                    """
                    INSERT INTO orders(customer, phone, address, total)
                    VALUES (?, ?, ?, ?)
                    """,
                    (customer, phone, address, total)
                )

                order_id = cursor.lastrowid
                conn.commit()
                conn.close()

                try:
                    authority = payment_request(
                        total,
                        "SMART WATCH order " + str(order_id),
                        mobile=phone
                    )

                    conn = database()
                    conn.execute(
                        "UPDATE orders SET authority=? WHERE id=?",
                        (authority, order_id)
                    )
                    conn.commit()
                    conn.close()

                    self.redirect(
                        "https://www.zarinpal.com/pg/StartPay/" +
                        urllib.parse.quote(authority)
                    )

                except Exception:
                    self.send_message(
                        "درگاه پرداخت تنظیم نشده یا درخواست پرداخت ناموفق بود."
                    )

            else:
                self.send_page(
                    self.page("Not Found", "<h2>Not Found</h2>"),
                    status=404
                )

        except Exception:
            self.send_message("خطا در پردازش درخواست. اطلاعات را بررسی کنید.")


if __name__ == "__main__":
    setup_database()

    server = ThreadingHTTPServer(
        (HOST, PORT),
        StoreHandler
    )

    print("SMART WATCH SERVER STARTED")
    print("HOST:", HOST)
    print("PORT:", PORT)

    server.serve_forever()
