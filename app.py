import json, re, sqlite3, time, os, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
DB = os.environ.get("DB_PATH", "/data/khata.db")
C = {"Gupta ji": ("गुप्ता जी", ["gupta", "गुप्ता"], 700), "Ramesh": ("रमेश", ["ramesh", "रमेश"], 250), "Sunita": ("सुनीता", ["sunita", "सुनीता"], 0)}
W = {"एक":1,"ek":1,"दो":2,"do":2,"तीन":3,"teen":3,"चार":4,"char":4,"पाँच":5,"पांच":5,"paanch":5,"panch":5,"छह":6,"सात":7,"saat":7,"आठ":8,"aath":8,"नौ":9,"nau":9,"दस":10,"das":10}

def db():
    os.makedirs(os.path.dirname(DB) or ".", exist_ok=True)
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    c.execute("create table if not exists h(id text primary key, ts real, speaker text, kind text, customer text, amount int)")
    if not c.execute("select 1 from h limit 1").fetchone():
        for k, v in C.items():
            if v[2]: c.execute("insert into h values(?,?,?,?,?,?)", (str(uuid.uuid4()), time.time(), "Shop", "opening", k, v[2]))
        c.commit()
    return c

def bal(c, k):
    r = c.execute("select coalesce(sum(case kind when 'payment' then -amount else amount end),0) b from h where customer=?", (k,)).fetchone()
    return r["b"]

def num(t):
    m = re.search(r"\d[\d,]*", t)
    if m: return int(m.group().replace(",", ""))
    ws = t.split()
    for i, w in enumerate(ws):
        p = ws[i-1] if i else ""
        if w in ("सौ", "sau"):
            return 150 if p in ("डेढ़", "डेढ", "dedh") else 250 if p in ("ढाई", "dhai") else W.get(p, 1) * 100
        if w in ("हज़ार", "हजार", "hazaar", "hazar"): return W.get(p, 1) * 1000
    return None

def parse(text, c):
    t = text.lower().strip()
    cu = next((k for k, v in C.items() if any(a in t for a in v[1])), None)
    hi = C[cu][0] if cu else ""
    if re.search(r"कितना|kitna", t):
        if not cu: return {"say": "किसका हिसाब देखना है? नाम बोलिए।"}
        return {"say": f"{hi} का कुल बाकी {bal(c, cu)} रुपये है।"}
    pay = re.search(r"दिए|दिये|diye|jama|जमा", t) and re.search(r"\bne\b|ने", t)
    cr = re.search(r"लिखो|likho|उधार|udhaar|udhar", t)
    if not (pay or cr): return {"say": "आवाज़ साफ़ नहीं आई, दोबारा बोलिए।"}
    if not cu: return {"say": "नाम समझ नहीं आया। ग्राहक का नाम दोबारा बोलिए।"}
    a = num(t)
    if not a: return {"say": "कितने रुपये? दोबारा बोलिए।"}
    kind = "payment" if pay else "credit"
    word = "जमा" if pay else "उधार"
    return {"say": f"{hi}, {a} रुपये {word}। सही है?", "pending": {"kind": kind, "customer": cu, "amount": a}}

class H(BaseHTTPRequestHandler):
    def send(self, d, code=200, ct="application/json"):
        b = d if isinstance(d, bytes) else json.dumps(d).encode()
        self.send_response(code); self.send_header("Content-Type", ct); self.send_header("Content-Length", len(b)); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/api/state":
            c = db()
            cs = [{"name": k, "hi": v[0], "balance": bal(c, k)} for k, v in C.items()]
            h = [dict(r) for r in c.execute("select * from h order by ts desc limit 15")]
            return self.send({"customers": cs, "history": h})
        self.send(open(os.path.join(os.path.dirname(__file__), "index.html"), "rb").read(), ct="text/html; charset=utf-8")
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        c = db()
        if self.path == "/api/parse": return self.send(parse(d.get("text", ""), c))
        p = d.get("pending", {})
        if p.get("customer") not in C or p.get("kind") not in ("credit", "payment") or not isinstance(p.get("amount"), int) or not 0 < p["amount"] <= 1000000:
            return self.send({"say": "यह एंट्री सही नहीं है, सेव नहीं हुई।"}, 400)
        c.execute("insert into h values(?,?,?,?,?,?)", (str(uuid.uuid4()), time.time(), d.get("speaker", "Shop"), p["kind"], p["customer"], p["amount"])); c.commit()
        return self.send({"say": f"{C[p['customer']][0]} का कुल बाकी {bal(c, p['customer'])} रुपये है।"})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", 8000))), H).serve_forever()
