import os
import sqlite3
from flask import Flask, jsonify, render_template, request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "food.db")

app = Flask(__name__)

SAMPLE_MENU = [
    ("Margherita Pizza", "Pizza", 199),
    ("Veg Burger", "Burger", 99),
    ("Chicken Burger", "Burger", 139),
    ("Veg Biryani", "Rice", 149),
    ("Chicken Biryani", "Rice", 189),
    ("Paneer Wrap", "Wraps", 119),
    ("French Fries", "Snacks", 79),
    ("Cold Coffee", "Drinks", 89),
    ("Lemon Soda", "Drinks", 49),
    ("Chocolate Brownie", "Dessert", 99),
]


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS menu (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            total INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Placed',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            menu_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            price INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id)
        );
        """
    )
    if conn.execute("SELECT COUNT(*) FROM menu").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO menu (name, category, price) VALUES (?, ?, ?)", SAMPLE_MENU
        )
    conn.commit()
    conn.close()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/menu")
def api_menu():
    conn = get_db()
    rows = conn.execute("SELECT * FROM menu ORDER BY category, name").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/order", methods=["POST"])
def api_order():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    phone = (data.get("phone") or "").strip()
    address = (data.get("address") or "").strip()
    items = data.get("items") or []

    if not name or not phone or not address:
        return jsonify({"error": "Please fill name, phone and address."}), 400
    if not items:
        return jsonify({"error": "Your cart is empty."}), 400

    conn = get_db()
    total = 0
    lines = []
    for it in items:
        try:
            menu_id = int(it["id"])
            qty = int(it["qty"])
        except (KeyError, ValueError, TypeError):
            conn.close()
            return jsonify({"error": "Bad cart data."}), 400
        if qty < 1:
            continue
        row = conn.execute("SELECT * FROM menu WHERE id = ?", (menu_id,)).fetchone()
        if row is None:
            conn.close()
            return jsonify({"error": "Item not found."}), 400
        total += row["price"] * qty
        lines.append((row["id"], row["name"], row["price"], qty))

    if not lines:
        conn.close()
        return jsonify({"error": "Your cart is empty."}), 400

    cur = conn.execute(
        "INSERT INTO orders (customer_name, phone, address, total) VALUES (?, ?, ?, ?)",
        (name, phone, address, total),
    )
    order_id = cur.lastrowid
    conn.executemany(
        "INSERT INTO order_items (order_id, menu_id, name, price, quantity) VALUES (?, ?, ?, ?, ?)",
        [(order_id, m, n, p, q) for (m, n, p, q) in lines],
    )
    conn.commit()
    conn.close()
    return jsonify({"order_id": order_id, "total": total})


@app.route("/api/orders")
def api_orders():
    conn = get_db()
    orders = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    result = []
    for o in orders:
        items = conn.execute(
            "SELECT name, price, quantity FROM order_items WHERE order_id = ?",
            (o["id"],),
        ).fetchall()
        d = dict(o)
        d["items"] = [dict(i) for i in items]
        result.append(d)
    conn.close()
    return jsonify(result)


init_db()

if __name__ == "__main__":
    app.run(debug=True)
