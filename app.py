"""DukaanAI: a voice-first udhaar and stock ledger for kirana shops.

The browser handles speech (recognition and replies). This server does three jobs:
  1. parse   - turn a transcript into a *proposed* entry (nothing is saved)
  2. confirm - validate the proposed entry again, then save it
  3. state   - return balances, stock, restock list and history for the screen
"""
import json
import os
import re
import sqlite3
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

<<<<<<< HEAD
HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", "/data/khata.db")
IST_OFFSET = 19800  # seconds; "today" means today in India
=======
def db():
    os.makedirs(os.path.dirname(DB) or ".", exist_ok=True)
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    c.execute("create table if not exists h(id text primary key, ts real, speaker text, kind text, customer text, amount int)")
    if not c.execute("select 1 from h limit 1").fetchone():
        for k, v in C.items():
            if v[2]: c.execute("insert into h values(?,?,?,?,?,?)", (str(uuid.uuid4()), time.time(), "Shop", "opening", k, v[2]))
        c.commit()
    return c
>>>>>>> 3839f58ad8882791866cabf03ad8b02fc81443cd

# name -> (Hindi name, aliases heard in speech, opening udhaar)
CUSTOMERS = {
    "Gupta ji": ("गुप्ता जी", ["gupta", "गुप्ता"], 700),
    "Ramesh": ("रमेश", ["ramesh", "रमेश"], 250),
    "Sunita": ("सुनीता", ["sunita", "सुनीता"], 0),
}

# name -> (Hindi name, aliases, unit in Hindi, opening stock, price per unit, minimum stock)
ITEMS = {
    "chini": ("चीनी", ["chini", "cheeni", "चीनी"], "किलो", 12, 45, 5),
    "Maggi": ("मैगी", ["maggi", "magi", "मैगी"], "पैकेट", 20, 14, 10),
    "atta": ("आटा", ["atta", "aata", "आटा"], "किलो", 8, 40, 8),
    "tel": ("तेल", ["tel", "तेल"], "लीटर", 4, 150, 5),
}

# Spoken numbers (Hindi and Roman) used for amounts and quantities
NUMBER_WORDS = {
    "एक": 1, "ek": 1, "दो": 2, "do": 2, "तीन": 3, "teen": 3, "चार": 4, "char": 4,
    "पाँच": 5, "पांच": 5, "paanch": 5, "panch": 5, "छह": 6, "chhe": 6, "सात": 7,
    "saat": 7, "आठ": 8, "aath": 8, "नौ": 9, "nau": 9, "दस": 10, "das": 10,
    "बीस": 20, "bees": 20, "पचास": 50, "pachas": 50,
}

# Words that tell us what the shopkeeper means
RESTOCK = r"मँगवाना|मंगवाना|mangwana|mangana|restock"
SUMMARY = r"हिसाब|hisaab|hisab"
ASKING = r"कितना|कितनी|kitna|kitni|बची|bachi|बचा|bacha"
STOCK_IN = r"आई|आया|आए|आये|aayi|aaya|aaye"
SOLD = r"बिकी|बिका|बिके|biki|bika|bike|गए|गये|gaye|बेची|bechi|दिए|दिये|diye"
CREDIT_WORDS = r"उधार|udhaar|udhar|likho|लिखो"
PAID_WORDS = r"दिए|दिये|diye|jama|जमा"


# ---------------------------------------------------------------- database
def connect():
    """Open the database, creating tables and demo data on first run."""
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE IF NOT EXISTS ledger (id TEXT PRIMARY KEY, ts REAL, speaker TEXT,"
        " kind TEXT, customer TEXT, item TEXT, qty INTEGER, amount INTEGER)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS stock (name TEXT PRIMARY KEY, qty INTEGER)"
    )
    if not conn.execute("SELECT 1 FROM ledger LIMIT 1").fetchone():
        for name, info in CUSTOMERS.items():
            if info[2]:
                add_row(conn, "Shop", "opening", name, None, None, info[2])
        for name, info in ITEMS.items():
            conn.execute("INSERT OR IGNORE INTO stock VALUES (?, ?)", (name, info[3]))
        conn.commit()
    return conn


def add_row(conn, speaker, kind, customer, item, qty, amount):
    """Append one line to the ledger. Corrections are new lines, never edits."""
    conn.execute(
        "INSERT INTO ledger VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (str(uuid.uuid4()), time.time(), speaker, kind, customer, item, qty, amount),
    )


def balance_of(conn, customer):
    """What a customer owes: credit given minus payments received."""
    row = conn.execute(
        "SELECT COALESCE(SUM(CASE kind WHEN 'payment' THEN -amount ELSE amount END), 0) AS b"
        " FROM ledger WHERE customer = ? AND kind != 'cash_sale'",
        (customer,),
    ).fetchone()
    return row["b"]


def stock_of(conn, item):
    return conn.execute("SELECT qty FROM stock WHERE name = ?", (item,)).fetchone()["qty"]


def change_stock(conn, item, delta):
    conn.execute("UPDATE stock SET qty = qty + ? WHERE name = ?", (delta, item))


# ----------------------------------------------------------------- parsing
def parse_number(text):
    """Read digits ('500') or spoken numbers ('paanch sau', 'dedh sau')."""
    match = re.search(r"\d[\d,]*", text)
    if match:
        return int(match.group().replace(",", ""))
    words = text.split()
    for i, word in enumerate(words):
        before = words[i - 1] if i else ""
        if word in ("सौ", "sau"):
            if before in ("डेढ़", "डेढ", "dedh"):
                return 150
            if before in ("ढाई", "dhai"):
                return 250
            return NUMBER_WORDS.get(before, 1) * 100
        if word in ("हज़ार", "हजार", "hazaar", "hazar"):
            return NUMBER_WORDS.get(before, 1) * 1000
    for word in words:  # a plain word such as "teen" or "बीस"
        if word in NUMBER_WORDS:
            return NUMBER_WORDS[word]
    return None


def find_customer(text):
    for name, info in CUSTOMERS.items():
        if any(alias in text for alias in info[1]):
            return name
    return None


def find_item(text):
    for name, info in ITEMS.items():
        if any(alias in text for alias in info[1]):
            return name
    return None


def ask_again(message):
    return {"say": message}


def parse(text, conn):
    """Turn a transcript into a reply and, if it is a write, a pending entry."""
    t = text.lower().strip()
    customer, item = find_customer(t), find_item(t)

    if re.search(RESTOCK, t):
        return restock_reply(conn)
    if re.search(SUMMARY, t):
        return summary_reply(conn)
    if item:
        return parse_item_command(t, conn, customer, item)
    if re.search(r"कितना|kitna", t):
        if not customer:
            return ask_again("किसका हिसाब देखना है? नाम बोलिए।")
        return {"say": f"{CUSTOMERS[customer][0]} का कुल बाकी {balance_of(conn, customer)} रुपये है।"}
    return parse_money_command(t, customer)


def parse_money_command(t, customer):
    """Plain udhaar entries: 'Gupta ji ke 500 likho', 'Ramesh ne 100 diye'."""
    is_payment = re.search(PAID_WORDS, t) and re.search(r"\bne\b|ने", t)
    is_credit = re.search(CREDIT_WORDS, t)
    if not (is_payment or is_credit):
        return ask_again("आवाज़ साफ़ नहीं आई, दोबारा बोलिए।")
    if not customer:
        return ask_again("नाम समझ नहीं आया। ग्राहक का नाम दोबारा बोलिए।")
    amount = parse_number(t)
    if not amount:
        return ask_again("कितने रुपये? दोबारा बोलिए।")
    kind = "payment" if is_payment else "credit"
    word = "जमा" if is_payment else "उधार"
    return {
        "say": f"{CUSTOMERS[customer][0]}, {amount} रुपये {word}। सही है?",
        "pending": {"kind": kind, "customer": customer, "amount": amount},
    }


def parse_item_command(t, conn, customer, item):
    """Stock questions, stock arriving, and sales (cash or on credit)."""
    hindi, _, unit, _, price, _ = ITEMS[item]
    have = stock_of(conn, item)
    if re.search(ASKING, t):
        return {"say": f"{hindi} {have} {unit} बची है।"}
    qty = parse_number(t)
    if not qty:
        return ask_again(f"{hindi} कितना? दोबारा बोलिए।")
    if re.search(STOCK_IN, t):
        return {
            "say": f"{qty} {unit} {hindi} स्टॉक में जोड़ें। सही है?",
            "pending": {"kind": "add_stock", "item": item, "qty": qty},
        }
    if not re.search(SOLD, t):
        return ask_again("आवाज़ साफ़ नहीं आई, दोबारा बोलिए।")
    if qty > have:
        return ask_again(f"{hindi} सिर्फ़ {have} {unit} बची है।")
    amount = qty * price
    if customer and re.search(r"उधार|udhaar|udhar", t):
        return {
            "say": f"{CUSTOMERS[customer][0]} को {qty} {unit} {hindi} उधार, {amount} रुपये। सही है?",
            "pending": {"kind": "credit_sale", "customer": customer, "item": item,
                        "qty": qty, "amount": amount},
        }
    return {
        "say": f"{qty} {unit} {hindi} नकद बिकी, {amount} रुपये। सही है?",
        "pending": {"kind": "cash_sale", "item": item, "qty": qty, "amount": amount},
    }


def restock_reply(conn):
    low = low_stock(conn)
    if not low:
        return {"say": "अभी कुछ भी कम नहीं है।"}
    parts = [f"{i['hi']} {i['qty']} {i['unit']}" for i in low]
    return {"say": "ये सामान कम है: " + ", ".join(parts) + "।"}


def summary_reply(conn):
    start = ((time.time() + IST_OFFSET) // 86400) * 86400 - IST_OFFSET
    def total(kind):
        row = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS s FROM ledger WHERE kind = ? AND ts >= ?",
            (kind, start),
        ).fetchone()
        return row["s"]
    cash, credit, paid = total("cash_sale"), total("credit_sale") + total("credit"), total("payment")
    return {"say": f"आज नकद बिक्री {cash} रुपये, उधार {credit} रुपये, और वापस मिले {paid} रुपये।"}


# --------------------------------------------------------------- saving
def validate(entry):
    """Check a proposed entry. The server never trusts the browser."""
    kind = entry.get("kind")
    amount, qty = entry.get("amount"), entry.get("qty")
    if kind in ("credit", "payment", "credit_sale") and entry.get("customer") not in CUSTOMERS:
        return False
    if kind in ("cash_sale", "credit_sale", "add_stock") and entry.get("item") not in ITEMS:
        return False
    if kind not in ("credit", "payment", "credit_sale", "cash_sale", "add_stock"):
        return False
    if kind != "add_stock" and not (isinstance(amount, int) and 0 < amount <= 1000000):
        return False
    if kind in ("cash_sale", "credit_sale", "add_stock"):
        return isinstance(qty, int) and 0 < qty <= 10000
    return True


def save(conn, entry, speaker):
    kind, item, qty = entry["kind"], entry.get("item"), entry.get("qty")
    if kind in ("cash_sale", "credit_sale"):
        if qty > stock_of(conn, item):
            return None
        change_stock(conn, item, -qty)
    if kind == "add_stock":
        change_stock(conn, item, qty)
    add_row(conn, speaker, kind, entry.get("customer"), item, qty, entry.get("amount") or 0)
    conn.commit()
    if entry.get("customer"):
        name = entry["customer"]
        return f"{CUSTOMERS[name][0]} का कुल बाकी {balance_of(conn, name)} रुपये है।"
    return f"{ITEMS[item][0]} अब {stock_of(conn, item)} {ITEMS[item][2]} है।"


# ---------------------------------------------------------------- screen data
def low_stock(conn):
    rows = []
    for name, info in ITEMS.items():
        qty = stock_of(conn, name)
        if qty < info[5]:
            rows.append({"name": name, "hi": info[0], "unit": info[2], "qty": qty, "minimum": info[5]})
    return rows


def state(conn):
    customers = [{"name": n, "hi": i[0], "balance": balance_of(conn, n)} for n, i in CUSTOMERS.items()]
    items = [{"name": n, "hi": i[0], "unit": i[2], "qty": stock_of(conn, n), "minimum": i[5]}
             for n, i in ITEMS.items()]
    history = [dict(r) for r in conn.execute("SELECT * FROM ledger ORDER BY ts DESC LIMIT 15")]
    return {"customers": customers, "items": items, "restock": low_stock(conn), "history": history}


# ------------------------------------------------------------------- server
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/style.css": ("style.css", "text/css"),
          "/app.js": ("app.js", "application/javascript")}


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, code=200, content_type="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/state":
            return self.reply(state(connect()))
        filename, content_type = STATIC.get(self.path, STATIC["/"])
        with open(os.path.join(HERE, filename), "rb") as f:
            self.reply(f.read(), content_type=content_type)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        conn = connect()
        if self.path == "/api/parse":
            return self.reply(parse(body.get("text", ""), conn))
        entry = body.get("pending", {})
        if not validate(entry):
            return self.reply({"say": "यह एंट्री सही नहीं है, सेव नहीं हुई।"}, 400)
        message = save(conn, entry, body.get("speaker", "Shop"))
        if message is None:
            return self.reply({"say": "स्टॉक कम है, सेव नहीं हुआ।"}, 400)
        self.reply({"say": message})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
