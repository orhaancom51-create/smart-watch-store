
import os
import json
import html
import secrets
import sqlite3
import urllib.request
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie

# ============================================
# SMART WATCH
# ============================================

HOST = "127.0.0.1"
PORT = 8080

DB_FILE = "smart_watch.db"

ADMIN_PASSWORD = os.environ.get(
    "SMART_ADMIN_PASSWORD", "admin12345"
)

MERCHANT_ID = os.environ.get(
    "ZARINPAL_MERCHANT_ID", ""
)

CALLBACK_URL = os.environ.get(
    "SMART_CALLBACK_URL", ""
)

ZARINPAL_REQUEST = (
    "https://payment.zarinpal.com/pg/v4/payment/request.json"
)

ZARINPAL_VERIFY = (
    "https://payment.zarinpal.com/pg/v4/payment/verify.json"
)

ZARINPAL_START = (
    "https://payment.zarinpal.com/pg/StartPay/"
)

sessions = {}


# ============================================
# DATABASE
# ============================================

def database():
    db = sqlite3.connect(DB_FILE)
    db.row_factory = sqlite3.Row
    return db


def setup_database():
    db = database()

    db.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name_fa TEXT NOT NULL,
            name_en TEXT NOT NULL,
            description_fa TEXT,
            description_en TEXT,
            price INTEGER NOT NULL,
            image TEXT DEFAULT ''
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            total INTEGER NOT NULL,
            items TEXT NOT NULL DEFAULT '[]',
            status TEXT NOT NULL DEFAULT 'pending',
            authority TEXT DEFAULT '',
            ref_id TEXT DEFAULT ''
        )
    """)

    db.commit()
    db.close()


# ============================================
# HELPERS
# ============================================

def safe(value):
    return html.escape(str(value or ""), quote=True)


def text(form, name, default=""):
    return form.get(name, [default])[0].strip()


def make_page(title, content, lang):
    fa = lang == "fa"

    direction = "rtl" if fa else "ltr"

    home = "خانه" if fa else "Home"
    shop = "فروشگاه" if fa else "Shop"
    cart = "سبد خرید" if fa else "Cart"
    admin = "مدیریت" if fa else "Admin"

    language = "EN" if fa else "FA"
    other = "en" if fa else "fa"

    return f"""<!DOCTYPE html>
<html lang="{lang}" dir="{direction}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{safe(title)} | SMART WATCH</title>

<style>

* {{
    box-sizing: border-box;
}}

body {{
    margin: 0;
    background: #080811;
    color: white;
    font-family: Tahoma, Arial, sans-serif;
}}

header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 15px;
    padding: 20px 5%;
    background: #11111d;
    border-bottom: 1px solid #39304e;
}}

.logo {{
    font-size: 25px;
    font-weight: bold;
    color: white;
    text-shadow:
        0 0 10px #a855f7,
        0 0 20px #06b6d4;
}}

nav {{
    display: flex;
    flex-wrap: wrap;
    gap: 18px;
    align-items: center;
}}

a {{
    color: #ddd;
    text-decoration: none;
}}

a:hover {{
    color: #e879f9;
}}

.language {{
    border: 1px solid #a855f7;
    padding: 9px 15px;
    border-radius: 10px;
}}

main {{
    max-width: 1100px;
    margin: auto;
    padding: 30px 15px;
}}

.hero {{
    text-align: center;
    padding: 65px 15px;
    border-radius: 25px;
    border: 1px solid #9333ea;
    background:
        radial-gradient(circle at top left, #38205e, transparent 55%),
        radial-gradient(circle at bottom right, #123b50, transparent 50%),
        #11111d;
    box-shadow: 0 0 30px #9333ea33;
}}

.hero h1 {{
    font-size: clamp(35px, 7vw, 65px);
    text-shadow:
        0 0 12px #a855f7,
        0 0 30px #06b6d4;
}}

.hero p {{
    color: #ccc;
    font-size: 18px;
    line-height: 2;
}}

h2 {{
    color: #d8b4fe;
}}

.btn {{
    display: inline-block;
    border: none;
    border-radius: 11px;
    padding: 13px 22px;
    margin: 5px;
    color: white;
    background: linear-gradient(
        110deg,
        #7c3aed,
        #db2777,
        #0891b2
    );
    cursor: pointer;
    font-size: 15px;
}}

.btn:hover {{
    filter: brightness(1.2);
}}

.grid {{
    display: grid;
    grid-template-columns:
        repeat(auto-fit, minmax(230px, 1fr));
    gap: 20px;
    margin-top: 25px;
}}

.product {{
    background: #151522;
    border: 1px solid #45335e;
    border-radius: 18px;
    padding: 18px;
    box-shadow: 0 0 15px #9333ea22;
}}

.product img {{
    width: 100%;
    height: 190px;
    object-fit: contain;
    background: #20202d;
    border-radius: 12px;
}}

.price {{
    color: #67e8f9;
    font-size: 20px;
    font-weight: bold;
}}

.panel {{
    background: #151522;
    border: 1px solid #51436c;
    border-radius: 15px;
    padding: 20px;
    margin: 15px 0;
}}

input, textarea {{
    display: block;
    width: 100%;
    padding: 13px;
    margin: 9px 0 17px;
    border-radius: 9px;
    border: 1px solid #51436c;
    background: #20202d;
    color: white;
    font-size: 15px;
}}

textarea {{
    min-height: 100px;
    resize: vertical;
}}

label {{
    display: block;
    color: #ddd;
}}

footer {{
    text-align: center;
    color: #999;
    padding: 30px;
    border-top: 1px solid #333;
    margin-top: 40px;
}}

.notice {{
    background: #252039;
    border: 1px solid #7c3aed;
    padding: 15px;
    border-radius: 12px;
    line-height: 2;
}}

@media(max-width: 600px) {{
    header {{
        justify-content: center;
    }}

    nav {{
        justify-content: center;
    }}

    main {{
        padding: 20px 12px;
    }}
}}

</style>
</head>

<body>

<header>

<div class="logo">SMART WATCH</div>

<nav>
<a href="/?lang={lang}">{home}</a>
<a href="/shop?lang={lang}">{shop}</a>
<a href="/cart?lang={lang}">{cart}</a>
<a href="/admin?lang={lang}">{admin}</a>
<a class="language" href="/?lang={other}">{language}</a>
</nav>

</header>

<main>
{content}
</main>

<footer>
SMART WATCH | Premium Technology Store
</footer>

</body>
</html>"""


# ============================================
# SERVER
# ============================================

class StoreHandler(BaseHTTPRequestHandler):

    def setup_session(self):
        cookie = SimpleCookie()
        cookie.load(self.headers.get("Cookie", ""))

        sid = ""

        if "smart_session" in cookie:
            sid = cookie["smart_session"].value

        if sid not in sessions:
            sid = secrets.token_urlsafe(32)

            sessions[sid] = {
                "cart": {},
                "admin": False,
                "csrf": secrets.token_urlsafe(32)
            }

        self.sid = sid
        self.session = sessions[sid]

    def send_html(self, content, lang="fa", status=200):

        body = make_page(
            "SMART WATCH",
            content,
            lang
        ).encode("utf-8")

        self.send_response(status)

        self.send_header(
            "Content-Type",
            "text/html; charset=utf-8"
        )

        self.send_header(
            "Content-Length",
            str(len(body))
        )

        self.send_header(
            "Cache-Control",
            "no-store"
        )

        self.send_header(
            "Set-Cookie",
            "smart_session=" + self.sid +
            "; Path=/; HttpOnly; SameSite=Lax"
        )

        self.end_headers()
        self.wfile.write(body)

    def redirect(self, location):

        self.send_response(303)

        self.send_header(
            "Location",
            location
        )

        self.send_header(
            "Set-Cookie",
            "smart_session=" + self.sid +
            "; Path=/; HttpOnly; SameSite=Lax"
        )

        self.end_headers()

    def read_form(self):

        length = int(
            self.headers.get("Content-Length", 0)
        )

        if length > 100000:
            raise ValueError("Request too large")

        raw = self.rfile.read(length).decode("utf-8")

        return urllib.parse.parse_qs(raw)

    def valid_csrf(self, form):

        return secrets.compare_digest(
            text(form, "csrf"),
            self.session["csrf"]
        )

    def csrf_input(self):

        return (
            '<input type="hidden" name="csrf" value="' +
            safe(self.session["csrf"]) +
            '">'
        )

    def error_page(self, message, lang="fa", status=400):

        self.send_html(
            "<div class='panel'><h2>" +
            safe(message) +
            "</h2><a class='btn' href='/'>Home</a></div>",
            lang,
            status
        )

    # ========================================
    # GET
    # ========================================

    def do_GET(self):

        self.setup_session()

        parsed = urllib.parse.urlparse(self.path)

        path = parsed.path

        query = urllib.parse.parse_qs(parsed.query)

        lang = query.get("lang", ["fa"])[0]

        if lang not in ("fa", "en"):
            lang = "fa"

        fa = lang == "fa"

        # HOME

        if path == "/":

            content = f"""
            <section class="hero">

            <h1>SMART WATCH</h1>

            <h2>
            {"فروشگاه ساعت‌های هوشمند" if fa else "Smart Watch Store"}
            </h2>

            <p>
            {"دنیای تکنولوژی روی مچ دست شما" if fa else
            "Technology on Your Wrist"}
            </p>

            <a class="btn" href="/shop?lang={lang}">
            {"مشاهده فروشگاه" if fa else "Explore Store"}
            </a>

            </section>

            <div class="panel" style="text-align:center;margin-top:30px">

            <h2>
            {"به فروشگاه SMART WATCH خوش آمدید" if fa else
            "Welcome to SMART WATCH"}
            </h2>

            <p>
            {"محصول مورد نظر خود را از فروشگاه انتخاب کنید." if fa else
            "Find your favorite smart watch in our store."}
            </p>

            </div>
            """

            self.send_html(content, lang)
            return

        # SHOP

        if path == "/shop":

            db = database()

            products = db.execute(
                "SELECT * FROM products ORDER BY id DESC"
            ).fetchall()

            db.close()

            content = (
                "<h1>" +
                ("فروشگاه محصولات" if fa else "Our Products") +
                "</h1>"
            )

            if not products:

                content += (
                    "<div class='notice'>" +
                    ("هنوز محصولی در فروشگاه ثبت نشده است." if fa else
                    "No products have been added yet.") +
                    "</div>"
                )

            content += "<div class='grid'>"

            for p in products:

                name = p["name_fa"] if fa else p["name_en"]

                description = (
                    p["description_fa"] if fa
                    else p["description_en"]
                )

                image = ""

                if p["image"]:
                    image = (
                        "<img src='" +
                        safe(p["image"]) +
                        "' alt='Smart Watch'>"
                    )

                content += f"""

                <div class="product">

                {image}

                <h2>{safe(name)}</h2>

                <p>{safe(description)}</p>

                <p class="price">
                {p['price']:,} {"تومان" if fa else "Toman"}
                </p>

                <form method="post" action="/add">

                {self.csrf_input()}

                <input type="hidden" name="id" value="{p['id']}">

                <input type="hidden" name="lang" value="{lang}">

                <button class="btn">
                {"افزودن به سبد خرید" if fa else "Add to Cart"}
                </button>

                </form>

                </div>
                """

            content += "</div>"

            self.send_html(content, lang)
            return

        # CART

        if path == "/cart":

            db = database()

            content = (
                "<h1>" +
                ("سبد خرید" if fa else "Shopping Cart") +
                "</h1>"
            )

            total = 0

            for pid, quantity in self.session["cart"].items():

                p = db.execute(
                    "SELECT * FROM products WHERE id=?",
                    (int(pid),)
                ).fetchone()

                if not p:
                    continue

                subtotal = p["price"] * quantity

                total += subtotal

                name = (
                    p["name_fa"] if fa else p["name_en"]
                )

                content += f"""

                <div class="panel">

                <h2>{safe(name)}</h2>

                <p>
                {"تعداد" if fa else "Quantity"}: {quantity}
                </p>

                <p class="price">
                {subtotal:,} {"تومان" if fa else "Toman"}
                </p>

                <form method="post" action="/remove">

                {self.csrf_input()}

                <input type="hidden" name="id" value="{pid}">

                <input type="hidden" name="lang" value="{lang}">

                <button class="btn">
                {"حذف محصول" if fa else "Remove"}
                </button>

                </form>

                </div>
                """

            db.close()

            content += f"""
            <h2>
            {"مبلغ کل" if fa else "Total"}:
            {total:,} {"تومان" if fa else "Toman"}
            </h2>
            """

            if total:

                content += f"""
                <a class="btn" href="/checkout?lang={lang}">
                {"ادامه خرید و پرداخت" if fa else "Continue to Checkout"}
                </a>
                """

            else:

                content += (
                    "<p>" +
                    ("سبد خرید شما خالی است." if fa else
                    "Your shopping cart is empty.") +
                    "</p>"
                )

            self.send_html(content, lang)
            return

        # CHECKOUT

        if path == "/checkout":

            if not self.session["cart"]:

                self.redirect("/cart?lang=" + lang)
                return

            content = f"""

            <h1>
            {"اطلاعات خریدار" if fa else "Customer Information"}
            </h1>

            <div class="panel">

            <form method="post" action="/checkout">

            {self.csrf_input()}

            <input type="hidden" name="lang" value="{lang}">

            <label>
            {"نام و نام خانوادگی" if fa else "Full Name"}
            </label>

            <input name="customer" required maxlength="100">

            <label>
            {"شماره تماس" if fa else "Phone Number"}
            </label>

            <input name="phone" required maxlength="20">

            <label>
            {"نشانی کامل" if fa else "Full Address"}
            </label>

            <textarea name="address" required maxlength="1000"></textarea>

            <button class="btn">
            {"ثبت سفارش" if fa else "Place Order"}
            </button>

            </form>

            </div>
            """

            self.send_html(content, lang)
            return

        # ADMIN LOGIN

        if path == "/admin/login":

            content = f"""

            <div class="panel">

            <h1>SMART WATCH ADMIN</h1>

            <form method="post" action="/admin/login">

            {self.csrf_input()}

            <label>
            {"رمز مدیریت" if fa else "Admin Password"}
            </label>

            <input type="password" name="password" required>

            <button class="btn">
            {"ورود" if fa else "Login"}
            </button>

            </form>

            </div>
            """

            self.send_html(content, lang)
            return

        # ADMIN DASHBOARD

        if path == "/admin":

            if not self.session["admin"]:

                self.redirect("/admin/login?lang=" + lang)
                return

            db = database()

            products = db.execute(
                "SELECT * FROM products ORDER BY id DESC"
            ).fetchall()

            orders = db.execute(
                "SELECT * FROM orders ORDER BY id DESC LIMIT 50"
            ).fetchall()

            db.close()

            content = f"""

            <h1>SMART WATCH ADMIN</h1>

            <div class="panel">

            <h2>ADD PRODUCT | افزودن محصول</h2>

            <form method="post" action="/admin/add">

            {self.csrf_input()}

            <label>نام فارسی</label>
            <input name="name_fa" required maxlength="150">

            <label>English Name</label>
            <input name="name_en" required maxlength="150">

            <label>توضیحات فارسی</label>
            <textarea name="description_fa"></textarea>

            <label>English Description</label>
            <textarea name="description_en"></textarea>

            <label>Price in Toman</label>
            <input type="number" name="price" min="1" required>

            <label>Image URL (Optional)</label>
            <input name="image">

            <button class="btn">Add Product</button>

            </form>

            </div>

            <h2>PRODUCTS | محصولات</h2>
            """

            for p in products:

                content += f"""

                <div class="panel">

                <h3>{safe(p['name_en'])}</h3>

                <p>{p['price']:,} Toman</p>

                <form method="post" action="/admin/delete">

                {self.csrf_input()}

                <input type="hidden" name="id" value="{p['id']}">

                <button class="btn">Delete Product</button>

                </form>

                </div>
                """

            content += "<h2>ORDERS | سفارش‌ها</h2>"

            for order in orders:

                content += f"""

                <div class="panel">

                <h3>Order #{order['id']}</h3>

                <p>Customer: {safe(order['customer'])}</p>

                <p>Phone: {safe(order['phone'])}</p>

                <p>Address: {safe(order['address'])}</p>

                <p>Amount: {order['total']:,} Toman</p>

                <p>Status: {safe(order['status'])}</p>

                </div>
                """

            content += """

            <a class="btn" href="/admin/logout">Logout</a>

            """

            self.send_html(content, lang)
            return

        # ADMIN LOGOUT

        if path == "/admin/logout":

            self.session["admin"] = False

            self.redirect("/")
            return

        # PAYMENT CALLBACK

        if path == "/payment/callback":

            authority = query.get("Authority", [""])[0]

            status = query.get("Status", [""])[0]

            db = database()

            order = db.execute(
                "SELECT * FROM orders WHERE authority=?",
                (authority,)
            ).fetchone()

            if not order:

                db.close()

                self.send_html(
                    "<h1>Order not found</h1>",
                    lang,
                    404
                )
                return

            if order["status"] == "paid":

                db.close()

                self.send_html(
                    "<h1>Payment already confirmed</h1>",
                    lang
                )
                return

            if status != "OK" or not MERCHANT_ID:

                db.close()

                self.send_html(
                    "<h1>Payment Cancelled | پرداخت لغو شد</h1>",
                    lang
                )
                return

            data = {
                "merchant_id": MERCHANT_ID,
                "amount": order["total"] * 10,
                "authority": authority
            }

            request = urllib.request.Request(
                ZARINPAL_VERIFY,
                data=json.dumps(data).encode("utf-8"),
                headers={
                    "Content-Type": "application/json"
                },
                method="POST"
            )

            try:

                with urllib.request.urlopen(
                    request,
                    timeout=20
                ) as response:

                    result = json.loads(
                        response.read().decode("utf-8")
                    )

                payment_data = result.get("data", {})

                success = payment_data.get("code") in (100, 101)

                if success:

                    ref_id = str(
                        payment_data.get("ref_id", "")
                    )

                    db.execute(
                        """
                        UPDATE orders
                        SET status='paid', ref_id=?
                        WHERE id=? AND status='pending'
                        """,
                        (ref_id, order["id"])
                    )

                    db.commit()

            except Exception:

                success = False

            db.close()

            if success:

                self.send_html(
                    f"""
                    <div class="hero">
                    <h1>Payment Successful</h1>
                    <h2>پرداخت با موفقیت انجام شد</h2>
                    <p>Order #{order['id']}</p>
                    </div>
                    """,
                    lang
                )

            else:

                self.send_html(
                    "<h1>Payment Verification Failed</h1>",
                    lang
                )

            return

        self.send_html("<h1>404 - Page Not Found</h1>", lang, 404)

    # ========================================
    # POST
    # ========================================

    def do_POST(self):

        self.setup_session()

        try:

            form = self.read_form()

        except Exception:

            self.error_page("Invalid request", "en", 400)
            return

        lang = text(form, "lang", "fa")

        if lang not in ("fa", "en"):
            lang = "fa"

        if not self.valid_csrf(form):

            self.error_page(
                "Security token expired. Refresh the page.",
                lang,
                403
            )
            return

        path = urllib.parse.urlparse(self.path).path

        # LOGIN

        if path == "/admin/login":

            password = text(form, "password")

            if secrets.compare_digest(
                password,
                ADMIN_PASSWORD
            ):

                self.session["admin"] = True

                self.redirect("/admin")

            else:

                self.error_page(
                    "رمز مدیریت اشتباه است.",
                    lang,
                    401
                )

            return

        # ADD PRODUCT

        if path == "/admin/add":

            if not self.session["admin"]:

                self.redirect("/admin/login")
                return

            try:

                price = int(text(form, "price", "0"))

                if price <= 0:
                    raise ValueError()

                image_url = text(form, "image")

                if image_url:

                    parsed_image = urllib.parse.urlparse(image_url)

                    if parsed_image.scheme not in ("http", "https"):
                        raise ValueError()

                db = database()

                db.execute(
                    """
                    INSERT INTO products
                    (
                        name_fa,
                        name_en,
                        description_fa,
                        description_en,
                        price,
                        image
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        text(form, "name_fa"),
                        text(form, "name_en"),
                        text(form, "description_fa"),
                        text(form, "description_en"),
                        price,
                        image_url
                    )
                )

                db.commit()
                db.close()

            except ValueError:

                self.error_page(
                    "Invalid price or image URL",
                    "en",
                    400
                )
                return

            self.redirect("/admin")
            return

        # DELETE PRODUCT

        if path == "/admin/delete":

            if not self.session["admin"]:

                self.redirect("/admin/login")
                return

            try:

                pid = int(text(form, "id", "0"))

                db = database()

                db.execute(
                    "DELETE FROM products WHERE id=?",
                    (pid,)
                )

                db.commit()
                db.close()

            except ValueError:
                pass

            self.redirect("/admin")
            return

        # ADD TO CART

        if path == "/add":

            try:

                pid = int(text(form, "id"))

                db = database()

                product = db.execute(
                    "SELECT id FROM products WHERE id=?",
                    (pid,)
                ).fetchone()

                db.close()

                if product:

                    key = str(pid)

                    quantity = self.session["cart"].get(key, 0)

                    if quantity < 20:

                        self.session["cart"][key] = quantity + 1

            except ValueError:
                pass

            self.redirect("/cart?lang=" + lang)
            return

        # REMOVE FROM CART

        if path == "/remove":

            pid = text(form, "id")

            self.session["cart"].pop(pid, None)

            self.redirect("/cart?lang=" + lang)
            return

        # CHECKOUT

        if path == "/checkout":

            customer = text(form, "customer")

            phone = text(form, "phone")

            address = text(form, "address")

            if not customer or not phone or not address:

                self.error_page(
                    "اطلاعات خریدار کامل نیست.",
                    lang,
                    400
                )
                return

            if len(customer) > 100 or len(phone) > 20 or len(address) > 1000:

                self.error_page(
                    "اطلاعات وارد شده بیش از حد مجاز است.",
                    lang,
                    400
                )
                return

            if not self.session["cart"]:

                self.redirect("/cart?lang=" + lang)
                return

            db = database()

            total = 0
            items = []

            for pid, quantity in self.session["cart"].items():

                product = db.execute(
                    "SELECT * FROM products WHERE id=?",
                    (int(pid),)
                ).fetchone()

                if product:

                    total += product["price"] * quantity

                    items.append({
                        "id": product["id"],
                        "name": product["name_en"],
                        "quantity": quantity,
                        "price": product["price"]
                    })

            if total <= 0:

                db.close()

                self.error_page(
                    "سبد خرید خالی است.",
                    lang
                )
                return

            cursor = db.execute(
                """
                INSERT INTO orders
                (
                    customer,
                    phone,
                    address,
                    total,
                    items,
                    status
                )
                VALUES (?, ?, ?, ?, ?, 'pending')
                """,
                (
                    customer,
                    phone,
                    address,
                    total,
                    json.dumps(items, ensure_ascii=False)
                )
            )

            order_id = cursor.lastrowid

            db.commit()
            db.close()

            if not MERCHANT_ID or not CALLBACK_URL.startswith("https://"):

                self.send_html(
                    f"""
                    <div class="panel">

                    <h1>Order Created</h1>

                    <h2>سفارش ثبت شد</h2>

                    <p>Order ID: {order_id}</p>

                    <p>
                    برای پرداخت آنلاین باید شناسه پذیرنده زرین‌پال
                    و آدرس بازگشت HTTPS تنظیم شود.
                    </p>

                    <p>
                    Payment is not active yet.
                    </p>

                    </div>
                    """,
                    lang
                )
                return

            try:

                payment_data = {
                    "merchant_id": MERCHANT_ID,
                    "amount": total * 10,
                    "currency": "IRR",
                    "description": "SMART WATCH Order " + str(order_id),
                    "callback_url": CALLBACK_URL,
                    "metadata": {
                        "order_id": str(order_id)
                    }
                }

                request = urllib.request.Request(
                    ZARINPAL_REQUEST,
                    data=json.dumps(payment_data).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json"
                    },
                    method="POST"
                )

                with urllib.request.urlopen(
                    request,
                    timeout=20
                ) as response:

                    result = json.loads(
                        response.read().decode("utf-8")
                    )

                payment_info = result.get("data", {})

                if payment_info.get("code") != 100:

                    raise Exception("Payment request rejected")

                authority = payment_info["authority"]

                db = database()

                db.execute(
                    "UPDATE orders SET authority=? WHERE id=?",
                    (authority, order_id)
                )

                db.commit()
                db.close()

                self.redirect(
                    ZARINPAL_START + authority
                )

            except Exception:

                self.error_page(
                    "اتصال به درگاه پرداخت ناموفق بود.",
                    lang,
                    503
                )

            return

        self.error_page("Invalid request", lang, 404)


# ============================================
# RUN SERVER
# ============================================

if __name__ == "__main__":

    setup_database()

    print("=" * 50)
    print("SMART WATCH SERVER")
    print("=" * 50)

    print("Website:")
    print("http://127.0.0.1:8080")

    print("Admin:")
    print("http://127.0.0.1:8080/admin")

    print("=" * 50)

    server = ThreadingHTTPServer(
        (HOST, PORT),
        StoreHandler
    )

    try:

        server.serve_forever()

    except KeyboardInterrupt:

        print("Server stopped.")

    finally:

        server.server_close()
