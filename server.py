#!/usr/bin/env python3
"""HTML Hosting + Telegram Mini Bot.
Member HTML paste/upload kore link /s/<id> pay, coding server-e thake.
QuickPay design (dark blue + gold, side drawer, bottom Home+Menu, SVG icon, real pay logo).
Plan system: admin plan banay (name/price/days/site limit), member plan kine hosting kore.
Deposit manual + QuickPay auto, balance diye plan kena.
Admin Panel full control. Python stdlib + SQLite.
Honest limit: browser-e page cholte HTML browser-e jetei hobe, view-source
100% lukano jay na; encoded + right-click badha diye shohoj copy bondho.
"""
import os, sqlite3, hashlib, hmac, secrets, base64, json, time, re, html as htmlmod
import threading, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, quote

PORT = int(os.environ.get("PORT", "8080"))
DATA = os.environ.get("DATA_DIR", "/data" if os.path.isdir("/data") else os.path.join(os.path.dirname(__file__), "data"))
os.makedirs(DATA, exist_ok=True)
DB = os.path.join(DATA, "hosting.db")
# Admin-er kono password nai: shudhu mini bot theke Telegram ID mille Admin.
ADMIN_TG_ID = os.environ.get("ADMIN_TELEGRAM_ID", "5742494294").strip()
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
PUBLIC_URL = os.environ.get("PUBLIC_URL", "").rstrip("/")
if not PUBLIC_URL and os.environ.get("RAILWAY_PUBLIC_DOMAIN"):
    PUBLIC_URL = "https://" + os.environ["RAILWAY_PUBLIC_DOMAIN"]
QUICKPAY_URL = os.environ.get("QUICKPAY_URL", "https://web-production-03820eb5.up.railway.app").rstrip("/")

DEFAULTS = {
    "site_name": "HTML Hosting", "welcome": "HTML দাও, নিজের লিংক নাও। কোডিং সার্ভারেই থাকবে।",
    "announcement": "", "max_html_kb": "512",
    "manual_on": "1", "auto_on": "1", "maintenance": "0",
    "bkash_number": "", "nagad_number": "", "rocket_number": "",
    "deposit_min": "10", "deposit_max": "200000", "quickpay_brand_key": "",
}

def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,pass TEXT,created INT,banned INT DEFAULT 0)")
    c.execute("CREATE TABLE IF NOT EXISTS sites(id TEXT PRIMARY KEY,user_id INT,name TEXT,html TEXT,views INT DEFAULT 0,created INT,enabled INT DEFAULT 1)")
    c.execute("CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user_id INT,created INT)")
    c.execute("CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT)")
    c.execute("""CREATE TABLE IF NOT EXISTS deposits(id INTEGER PRIMARY KEY,user_id INT,kind TEXT,method TEXT,
        amount REAL,trx_id TEXT,payment_id TEXT,status TEXT DEFAULT 'pending',credited INT DEFAULT 0,created INT,note TEXT)""")
    cols = [r[1] for r in c.execute("PRAGMA table_info(users)")]
    for col, typ in [("balance", "REAL DEFAULT 0"), ("telegram_id", "TEXT"), ("name", "TEXT DEFAULT ''"),
                     ("plan_id", "INT"), ("plan_name", "TEXT DEFAULT ''"),
                     ("plan_until", "INT DEFAULT 0"), ("plan_sites", "INT DEFAULT 0")]:
        if col not in cols: c.execute(f"ALTER TABLE users ADD COLUMN {col} {typ}")
    c.execute("""CREATE TABLE IF NOT EXISTS plans(id INTEGER PRIMARY KEY,name TEXT,price REAL,
        days INT,site_limit INT,enabled INT DEFAULT 1,created INT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS plan_sales(id INTEGER PRIMARY KEY,user_id INT,plan_id INT,
        plan_name TEXT,price REAL,days INT,site_limit INT,created INT)""")
    if not c.execute("SELECT id FROM plans LIMIT 1").fetchone() and \
       not c.execute("SELECT v FROM settings WHERE k='plans_seeded'").fetchone():
        now = int(time.time())
        for nm, pr, dy, sl in [("Starter", 50, 30, 5), ("Pro", 100, 30, 20), ("Premium", 250, 90, 0)]:
            c.execute("INSERT INTO plans(name,price,days,site_limit,created) VALUES(?,?,?,?,?)", (nm, pr, dy, sl, now))
        c.execute("INSERT OR REPLACE INTO settings VALUES('plans_seeded','1')")
        c.commit()
    return c

def hashpw(p): return hashlib.sha256(("salt:" + p).encode()).hexdigest()
def setting(c, k):
    r = c.execute("SELECT v FROM settings WHERE k=?", (k,)).fetchone()
    return r["v"] if r else DEFAULTS.get(k, "")
def set_setting(c, k, v): c.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (k, str(v)))
def money(v):
    v = float(v or 0); return f"৳{v:,.2f}".replace(".00", "")
def esc(v): return htmlmod.escape(str(v if v is not None else ""), quote=True)
def is_admin(u):
    return bool(u) and bool(u["telegram_id"]) and str(u["telegram_id"]) == str(ADMIN_TG_ID)

def migrate_legacy_admin(c):
    """Purono email/password admin account thakle password login bondho kore
    data Telegram admin account-e niye jay. Admin ekhon shudhu Telegram ID."""
    legacy = c.execute("SELECT * FROM users WHERE email='admin@hosting.local'").fetchone()
    if not legacy: return
    tg = c.execute("SELECT * FROM users WHERE telegram_id=? OR email=?",
                   (str(ADMIN_TG_ID), f"tg{ADMIN_TG_ID}@telegram.local")).fetchone()
    c.execute("DELETE FROM sessions WHERE user_id=?", (legacy["id"],))
    if tg and tg["id"] != legacy["id"]:
        c.execute("UPDATE sites SET user_id=? WHERE user_id=?", (tg["id"], legacy["id"]))
        c.execute("UPDATE deposits SET user_id=? WHERE user_id=?", (tg["id"], legacy["id"]))
        c.execute("UPDATE users SET balance=balance+?,telegram_id=? WHERE id=?",
                  (legacy["balance"] or 0, str(ADMIN_TG_ID), tg["id"]))
        c.execute("DELETE FROM users WHERE id=?", (legacy["id"],))
    else:
        c.execute("UPDATE users SET email=?,telegram_id=?,pass=? WHERE id=?",
                  (f"tg{ADMIN_TG_ID}@telegram.local", str(ADMIN_TG_ID),
                   hashpw(secrets.token_hex(32)), legacy["id"]))
    c.commit()

def credit_once(c, dep_id, status):
    """Ekbar-i balance credit. True hole credit holo."""
    cur = c.execute("UPDATE deposits SET status=?,credited=1 WHERE id=? AND credited=0", (status, dep_id))
    if cur.rowcount:
        d = c.execute("SELECT * FROM deposits WHERE id=?", (dep_id,)).fetchone()
        c.execute("UPDATE users SET balance=balance+? WHERE id=?", (d["amount"], d["user_id"]))
        return True
    return False

ICONS = {
 "home": '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/><path d="M9.5 21v-6h5v6"/>',
 "menu": '<path d="M4 6h16M4 12h16M4 18h16"/>',
 "crown": '<path d="M4 19h16"/><path d="M5 19 3.5 9l5 4L12 5l3.5 8 5-4L19 19z"/>',
 "plus": '<path d="M12 5v14M5 12h14"/>',
 "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c2.5 2.6 3.8 5.7 3.8 9S14.5 18.4 12 21c-2.5-2.6-3.8-5.7-3.8-9S9.5 5.6 12 3z"/>',
 "wallet": '<path d="M3 7a2 2 0 0 1 2-2h13a1 1 0 0 1 1 1v2"/><path d="M3 7v10a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-8a1 1 0 0 0-1-1H5a2 2 0 0 1-2-2z"/><circle cx="16.5" cy="14" r="1.2" fill="currentColor"/>',
 "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-6 8-6s8 2 8 6"/>',
 "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.5 3-5.5 6.5-5.5s6.5 2 6.5 5.5"/><path d="M16 4.6a3.5 3.5 0 0 1 0 6.8M18.5 14.9c2 .7 3 2.3 3 5.1"/>',
 "bolt": '<path d="M13 2 4.5 13.5H11L9.5 22 19 10h-6.5z"/>',
 "banknote": '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="2.6"/><path d="M6 12h.01M18 12h.01"/>',
 "chart": '<path d="M4 20h17"/><path d="M7 20v-6M12 20V6M17 20v-9"/>',
 "sliders": '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
 "bot": '<path d="M12 3v3"/><circle cx="12" cy="3" r="1"/><rect x="4" y="7" width="16" height="12" rx="3"/><circle cx="9" cy="13" r="1.2" fill="currentColor"/><circle cx="15" cy="13" r="1.2" fill="currentColor"/><path d="M9.5 16.5h5"/>',
 "eye": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
 "link": '<path d="M10 14a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 10a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>',
 "upload": '<path d="M12 16V4M6.5 9.5 12 4l5.5 5.5"/><path d="M4 20h16"/>',
 "check": '<path d="M4 12.5 9.5 18 20 6.5"/>',
 "x": '<path d="M6 6l12 12M18 6L6 18"/>',
 "trash": '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/>',
 "edit": '<path d="M16.5 4.5a2.1 2.1 0 0 1 3 3L8 19l-4 1 1-4z"/>',
 "copy": '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1"/>',
 "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
 "shield": '<path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z"/><path d="M9 12l2 2 4-4"/>',
 "card": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18"/>',
 "layers": '<path d="M12 3 3 8l9 5 9-5z"/><path d="M3 13l9 5 9-5"/>',
 "sales": '<path d="M6 3h12v18l-2-1.5L14 21l-2-1.5L10 21l-2-1.5L6 21z"/><path d="M9 8h6M9 12h6"/>',
}
def icon(name, size=20):
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="currentColor" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-4px">'
            f'{ICONS.get(name, ICONS["home"])}</svg>')

def plan_info(c, u):
    """Member-er current plan. active hole hosting cholbe."""
    if not u or not u["plan_id"]:
        return {"active": False, "name": "", "until": 0, "sites": 0, "days_left": 0, "lifetime": False}
    until = u["plan_until"] or 0
    lifetime = until == 0
    active = lifetime or until > int(time.time())
    days_left = 0 if lifetime else max(0, (until - int(time.time()) + 86399) // 86400)
    return {"active": active, "name": u["plan_name"] or "Plan", "until": until,
            "sites": u["plan_sites"] or 0, "days_left": days_left, "lifetime": lifetime}

def fmt_date(ts):
    return time.strftime("%d %b %Y", time.localtime(ts)) if ts else "Lifetime"

PAY_LOGOS = {"bkash": "/img/bkash.png", "nagad": "/img/nagad.jpg", "rocket": "/img/rocket.jpg"}
def pay_logo(m, cls="paylogo"):
    return f'<img class="{cls}" src="{PAY_LOGOS[m]}" alt="{m}">'

def qp_call(path, brand_key, payload):
    req = urllib.request.Request(QUICKPAY_URL + path, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "BRAND-KEY": brand_key}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode() or "{}")
        except Exception: return e.code, {"msg": "QuickPay error"}
    except Exception as e:
        return 0, {"msg": f"QuickPay server-e jogajog hoy ni: {e}"}

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&display=swap');
*{box-sizing:border-box;font-family:'Hind Siliguri',system-ui,sans-serif;-webkit-tap-highlight-color:transparent}
body{margin:0;background:#050f33;color:#e3ecff;min-height:100vh}
.wrap{max-width:560px;margin:auto;padding:14px 14px 96px}
.top{display:flex;align-items:center;gap:11px;background:#071a4d;border:1px solid #12306e;border-radius:22px;padding:13px 15px;margin-bottom:13px}
.avatar{width:48px;height:48px;border-radius:15px;background:linear-gradient(135deg,#ffd23e,#f5a623);color:#071a4d;display:grid;place-items:center;font-weight:700;font-size:21px;flex:none}
.logo{width:48px;height:48px;border-radius:15px;background:linear-gradient(135deg,#0b3fa8,#155eef);border:1px solid #ffd23e;color:#ffd23e;display:grid;place-items:center;flex:none}
h1{font-size:18px;margin:0;line-height:1.25}h2{font-size:18px;margin:8px 0}h3{margin:6px 0;font-size:16px}
.sub{font-size:12.5px;color:#9db8e8}
.balpill{margin-left:auto;background:rgba(255,210,62,.14);border:1px solid rgba(255,210,62,.55);color:#ffd23e;
border-radius:99px;padding:7px 14px;font-weight:700;font-size:14.5px;white-space:nowrap}
.card{background:#071a4d;border:1px solid #12306e;border-radius:22px;padding:17px;margin:12px 0}
.hero{background:linear-gradient(120deg,#0b3fa8,#155eef 60%,#2b8cff);border:1px solid #1d6fe0;border-radius:24px;padding:20px;margin:12px 0;position:relative;overflow:hidden}
.hero:after{content:'';position:absolute;right:-46px;top:-46px;width:170px;height:170px;border-radius:50%;background:rgba(255,210,62,.18)}
.hero .lab{font-size:14px;color:#ffe27a;font-weight:600}.hero .amt{font-size:38px;font-weight:700;line-height:1.15;margin:2px 0 13px;color:#fff}
.hero .row{position:relative;z-index:1}
.wbtn{background:linear-gradient(90deg,#ffd23e,#f5a623);color:#071a4d!important;padding:10px 20px;border-radius:13px;font-weight:700;text-decoration:none;font-size:15px;display:inline-flex;gap:7px;align-items:center}
.gbtn{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.45);color:#fff!important;padding:10px 20px;border-radius:13px;font-weight:700;text-decoration:none;font-size:15px;display:inline-flex;gap:7px;align-items:center}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:12px 0}
.grid2{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin:12px 0}
.stat{background:#071a4d;border:1px solid #12306e;border-radius:19px;padding:14px 13px}
.stat .ic{width:38px;height:38px;border-radius:12px;display:grid;place-items:center;margin-bottom:9px;color:#fff}
.stat b{font-size:19px;display:block;line-height:1.2}.stat span{font-size:12px;color:#9db8e8}
.i1{background:linear-gradient(135deg,#ffd23e,#f5a623);color:#071a4d!important}.i2{background:linear-gradient(135deg,#38b6ff,#155eef)}
.i3{background:linear-gradient(135deg,#00a86b,#047857)}.i4{background:linear-gradient(135deg,#f5a623,#e8890c)}
.i5{background:linear-gradient(135deg,#e2136e,#a30d4f)}.i6{background:linear-gradient(135deg,#155eef,#0b3fa8)}
input,textarea,select{width:100%;padding:13px 15px;border-radius:14px;border:1px solid #1a3a7d;
background:#050f33;color:#fff;margin:6px 0 12px;font-size:15px}option{color:#111}
input:focus,textarea:focus,select:focus{outline:2px solid #ffd23e;border-color:transparent}
button,.btn{display:inline-flex;gap:7px;align-items:center;justify-content:center;background:linear-gradient(90deg,#ffd23e,#f5a623);color:#071a4d;border:0;
padding:11px 18px;border-radius:13px;font-weight:700;cursor:pointer;text-decoration:none;font-size:14.5px;margin:3px 2px}
.bigbtn{width:100%;padding:15px;font-size:16.5px;border-radius:15px;text-align:center}
.btn2{background:linear-gradient(90deg,#38b6ff,#155eef);color:#fff}.btn3{background:linear-gradient(90deg,#00a86b,#047857);color:#fff}
.btng{background:linear-gradient(90deg,#f5a623,#e8890c);color:#071a4d}.btnr{background:linear-gradient(90deg,#ef4444,#e11d48);color:#fff}
.btns{background:#0b2a66;color:#e3ecff;border:1px solid #1a3a7d}a{color:#ffd23e}.row{display:flex;gap:9px;flex-wrap:wrap;align-items:center}
.small{font-size:12.5px;color:#9db8e8}.badge{display:inline-block;padding:2px 10px;border-radius:99px;font-size:12px;font-weight:700}
.on{background:rgba(0,168,107,.2);color:#2ee6a8}.off{background:rgba(239,68,68,.18);color:#f87171}.pend{background:rgba(245,166,35,.2);color:#ffd23e}
.nav{position:fixed;left:50%;transform:translateX(-50%);width:min(560px,100%);bottom:0;background:rgba(5,15,51,.97);
border-top:1px solid #12306e;display:flex;justify-content:space-around;padding:8px 6px calc(8px + env(safe-area-inset-bottom));z-index:50}
.nav a{color:#9db8e8;text-decoration:none;font-size:12px;text-align:center;padding:6px 34px;border-radius:14px;font-weight:700}
.nav a svg{display:block;margin:0 auto 2px}
.nav a.act{color:#071a4d;background:linear-gradient(120deg,#ffd23e,#f5a623)}
.notice{background:rgba(245,166,35,.14);border:1px solid rgba(255,210,62,.45);border-radius:15px;padding:11px 14px;margin:10px 0;font-size:14px}
.err{background:rgba(239,68,68,.15);border:1px solid rgba(248,113,113,.45);border-radius:15px;padding:11px 14px;margin:10px 0}
.ok{background:rgba(0,168,107,.16);border:1px solid rgba(46,230,168,.45);border-radius:15px;padding:11px 14px;margin:10px 0}
label{font-size:13.5px;font-weight:600;color:#c9dbff}.switch{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:7px 0}
.switch input{width:auto;transform:scale(1.4);accent-color:#f5a623}
.drawer{position:fixed;inset:0;background:rgba(2,6,24,.66);z-index:80;display:none}.drawer.open{display:block}
.side{width:272px;max-width:86vw;height:100%;background:#071a4d;border-right:1px solid #12306e;padding:17px;overflow:auto}
.side .sbrand{display:flex;align-items:center;gap:10px;padding-bottom:14px;border-bottom:1px solid #12306e;margin-bottom:10px}
.side a{display:flex;align-items:center;gap:11px;color:#e3ecff;text-decoration:none;padding:12px 13px;border-radius:13px;margin:5px 0;font-weight:600;font-size:14.5px}
.side a svg{color:#ffd23e}
.side a.act{background:linear-gradient(90deg,#0b3fa8,#155eef);color:#fff;border:1px solid #1d6fe0}
.mono{word-break:break-all;font-size:13px}
.linkprev{border:1.5px dashed rgba(255,210,62,.6);background:rgba(255,210,62,.07);color:#ffe27a;border-radius:14px;padding:12px 15px;margin:6px 0 12px;font-size:14px;word-break:break-all}
.upload{border:1.5px dashed rgba(56,182,255,.65);background:rgba(21,94,239,.1);border-radius:16px;padding:20px;text-align:center;margin:6px 0 12px;cursor:pointer}
.upload b{display:block;font-size:15.5px}.upload span{font-size:12.5px;color:#9db8e8}
.seg{display:flex;background:#050f33;border:1px solid #12306e;border-radius:15px;padding:5px;margin:6px 0 12px}
.seg button{flex:1;margin:0;background:transparent;color:#9db8e8;border-radius:11px}
.seg button.act{background:linear-gradient(90deg,#ffd23e,#f5a623);color:#071a4d}
.paycard{border-radius:17px;padding:14px 16px;margin:9px 0;color:#fff;display:flex;align-items:center;gap:13px}
.pay-bkash{background:linear-gradient(120deg,#e2136e,#a30d4f)}.pay-nagad{background:linear-gradient(120deg,#f6921e,#d97706)}
.pay-rocket{background:linear-gradient(120deg,#7c3aed,#5b21b6)}
.paycard .mono{font-size:16px;font-weight:700}
.paylogo{width:52px;height:52px;object-fit:contain;background:#fff;border-radius:13px;padding:4px;flex:none}
.paylogo-sm{width:40px;height:40px;object-fit:contain;background:#fff;border-radius:10px;padding:3px;flex:none}
.sec{display:flex;align-items:center;gap:10px;margin:4px 0 8px}.sec .ic{width:36px;height:36px;border-radius:11px;display:grid;place-items:center;color:#fff}
.plancard{background:linear-gradient(150deg,#0b3fa8,#071a4d 70%);border:1px solid #1d6fe0;border-radius:22px;padding:18px;margin:12px 0;position:relative;overflow:hidden}
.plancard.hot{border:1.5px solid #ffd23e}
.plancard .pname{font-size:15px;font-weight:700;color:#ffe27a;display:flex;gap:8px;align-items:center}
.plancard .pprice{font-size:34px;font-weight:700;color:#fff;line-height:1.2}
.plancard .pprice span{font-size:14px;color:#9db8e8;font-weight:600}
.pfeat{display:flex;gap:8px;align-items:center;font-size:14px;margin:6px 0;color:#e3ecff}.pfeat svg{color:#2ee6a8;flex:none}
.progress{height:9px;background:#050f33;border-radius:99px;overflow:hidden;margin:8px 0}
.progress i{display:block;height:100%;background:linear-gradient(90deg,#ffd23e,#f5a623);border-radius:99px}
"""

def page(c, title, body, u=None, active="home", admin=False, msg="", err=""):
    name = esc(setting(c, "site_name"))
    ann = setting(c, "announcement")
    menu_items = [("/", "home", "হোম", "home"), ("/sites", "globe", "আমার সাইট", "sites"),
                  ("/create", "plus", "নতুন লিংক", "create"), ("/plan", "crown", "Plan", "plan"),
                  ("/deposit", "wallet", "ডিপোজিট", "deposit"), ("/profile", "user", "প্রোফাইল", "profile")]
    drawer_links = "".join(
        f'<a class="{"act" if active==k else ""}" href="{h}">{icon(i,19)}{t}</a>' for h, i, t, k in menu_items)
    drawer = f"""<div class=drawer id=drawer onclick="if(event.target==this)this.classList.remove('open')">
    <div class=side><div class=sbrand><div class=logo>{icon('globe',24)}</div>
    <div><h1>{name}</h1><div class=sub>{esc(setting(c,"welcome"))}</div></div></div>{drawer_links}</div></div>"""
    act_home = "act" if active == "home" else ""
    nav = (f'<a class="{act_home}" href="/">{icon("home",22)}Home</a>'
           f'<a href="#" id="menuBtn">{icon("menu",22)}Menu</a>')
    top = (f'<div class=avatar>{esc((u["name"] or "M")[:1].upper())}</div><div><h1>{esc(u["name"] or "Member")}</h1>'
           f'<div class=sub>ID: {esc(u["telegram_id"] or u["id"])}</div></div>'
           f'<div class=balpill>{money(u["balance"])}</div>') if u else \
          (f'<div class=logo>{icon("globe",24)}</div><div><h1>{name}</h1>'
           f'<div class=sub>{esc(setting(c,"welcome"))}</div></div>')
    return f"""<!doctype html><html lang=bn><head><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'><title>{esc(title)} | {name}</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script><style>{CSS}</style></head><body>
<div class=wrap><div class=top>{top}</div>
{f'<div class=notice>{esc(ann)}</div>' if ann else ''}
{f'<div class=ok>{esc(msg)}</div>' if msg else ''}{f'<div class=err>{esc(err)}</div>' if err else ''}
{body}</div>{drawer}<nav class=nav>{nav}</nav>
<script>
try{{var tg=window.Telegram&&Telegram.WebApp;if(tg){{tg.ready();tg.expand();
if(tg.initData&&!document.cookie.includes('tg_tried=1')){{
fetch('/api/tg-login',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{initData:tg.initData}})}})
.then(r=>r.json()).then(d=>{{document.cookie='tg_tried=1;path=/;max-age=3600';if(d.ok)location.reload();}}).catch(()=>{{}});}}}}}}catch(e){{}}
var mb=document.getElementById('menuBtn');if(mb)mb.onclick=function(e){{e.preventDefault();document.getElementById('drawer').classList.add('open');}};
function copyTxt(t){{navigator.clipboard&&navigator.clipboard.writeText(t);alert('Copy hoyeche: '+t);}}
</script></body></html>"""

ADMIN_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&display=swap');
*{box-sizing:border-box;font-family:'Hind Siliguri',system-ui,sans-serif;-webkit-tap-highlight-color:transparent}
body{margin:0;background:#050f33;color:#e3ecff;min-height:100vh}
.aside{position:fixed;left:0;top:0;bottom:0;width:248px;background:#071a4d;border-right:1px solid #12306e;padding:16px 13px;overflow:auto;z-index:60;transition:transform .25s}
.abrand{display:flex;align-items:center;gap:10px;padding:4px 6px 14px;border-bottom:1px solid #12306e;margin-bottom:10px}
.alogo{width:42px;height:42px;border-radius:13px;background:linear-gradient(135deg,#ffd23e,#f5a623);color:#071a4d;display:grid;place-items:center;flex:none}
.abrand b{font-size:16px;line-height:1.2}.abrand span{display:block;font-size:11.5px;color:#ffd23e;font-weight:700;letter-spacing:.6px}
.agroup{font-size:11px;font-weight:700;letter-spacing:1px;color:#7d9bd6;margin:15px 8px 6px}
.aside a{display:flex;align-items:center;gap:10px;color:#e3ecff;text-decoration:none;padding:10px;border-radius:13px;margin:3px 0;font-weight:600;font-size:14px}
.aside a i{width:32px;height:32px;border-radius:10px;display:grid;place-items:center;font-style:normal;color:#fff;flex:none}
.aside a.act{background:linear-gradient(90deg,#0b3fa8,#155eef);color:#fff;border:1px solid #1d6fe0}
.amain{margin-left:248px;padding:0 16px 40px}
.atop{position:sticky;top:0;background:rgba(5,15,51,.94);backdrop-filter:blur(8px);display:flex;align-items:center;gap:10px;padding:14px 2px;z-index:40}
.atop h1{font-size:19px;margin:0}.abadge{background:linear-gradient(90deg,#ffd23e,#f5a623);color:#071a4d;font-size:11px;font-weight:700;padding:4px 11px;border-radius:99px}
.menuBtn{display:none;background:#071a4d;border:1px solid #12306e;color:#ffd23e;border-radius:11px;padding:7px 11px;cursor:pointer}
.scrim{display:none}
.acontent{max-width:760px;margin:auto}
.card{background:#071a4d;border:1px solid #12306e;border-radius:19px;padding:16px;margin:11px 0}
h2{font-size:18px;margin:8px 0}h3{margin:6px 0;font-size:16px}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:11px 0}
.stat{background:#071a4d;border:1px solid #12306e;border-radius:17px;padding:13px}
.stat .ic{width:36px;height:36px;border-radius:11px;display:grid;place-items:center;margin-bottom:8px;color:#fff}
.stat b{font-size:18px;display:block;line-height:1.2}.stat span{font-size:12px;color:#9db8e8}
.i1{background:linear-gradient(135deg,#ffd23e,#f5a623);color:#071a4d!important}.i2{background:linear-gradient(135deg,#38b6ff,#155eef)}
.i3{background:linear-gradient(135deg,#00a86b,#047857)}.i4{background:linear-gradient(135deg,#f5a623,#e8890c)}
.i5{background:linear-gradient(135deg,#e2136e,#a30d4f)}.i6{background:linear-gradient(135deg,#155eef,#0b3fa8)}
input,textarea,select{width:100%;padding:12px 14px;border-radius:13px;border:1px solid #1a3a7d;background:#050f33;color:#fff;margin:5px 0 11px;font-size:14.5px}
input:focus,textarea:focus,select:focus{outline:2px solid #ffd23e;border-color:transparent}
button,.btn{display:inline-flex;gap:7px;align-items:center;justify-content:center;background:linear-gradient(90deg,#ffd23e,#f5a623);color:#071a4d;border:0;padding:10px 16px;border-radius:12px;font-weight:700;cursor:pointer;text-decoration:none;font-size:14px;margin:3px 2px}
.bigbtn{width:100%;padding:14px;font-size:15.5px;text-align:center}
.btn2{background:linear-gradient(90deg,#38b6ff,#155eef);color:#fff}.btn3{background:linear-gradient(90deg,#00a86b,#047857);color:#fff}
.btng{background:linear-gradient(90deg,#f5a623,#e8890c);color:#071a4d}.btnr{background:linear-gradient(90deg,#ef4444,#e11d48);color:#fff}
.btns{background:#0b2a66;color:#e3ecff;border:1px solid #1a3a7d}a{color:#ffd23e}.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.small{font-size:12.5px;color:#9db8e8}.badge{display:inline-block;padding:2px 10px;border-radius:99px;font-size:12px;font-weight:700}
.on{background:rgba(0,168,107,.2);color:#2ee6a8}.off{background:rgba(239,68,68,.18);color:#f87171}.pend{background:rgba(245,166,35,.2);color:#ffd23e}
.err{background:rgba(239,68,68,.15);border:1px solid rgba(248,113,113,.45);border-radius:14px;padding:11px 14px;margin:10px 0}
.ok{background:rgba(0,168,107,.16);border:1px solid rgba(46,230,168,.45);border-radius:14px;padding:11px 14px;margin:10px 0}
label{font-size:13.5px;font-weight:600;color:#c9dbff}.switch{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid #12306e}
.switch input{width:auto;transform:scale(1.35);accent-color:#f5a623}
.mono{word-break:break-all;font-size:13px}
.paylogo-sm{width:40px;height:40px;object-fit:contain;background:#fff;border-radius:10px;padding:3px;flex:none}
.shortcuts{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:11px 0}
.shortcuts a{background:#071a4d;border:1px solid #12306e;border-radius:17px;padding:14px 10px;text-align:center;text-decoration:none;color:#e3ecff;font-weight:700;font-size:13.5px}
.shortcuts i{width:40px;height:40px;border-radius:13px;display:grid;place-items:center;margin:0 auto 8px;font-style:normal;color:#fff}
@media(max-width:820px){.aside{transform:translateX(-105%);box-shadow:0 0 40px rgba(0,0,0,.4)}
.aside.open{transform:none}.amain{margin-left:0}.menuBtn{display:block}
.scrim.open{display:block;position:fixed;inset:0;background:rgba(2,6,24,.6);z-index:55}}
@media(max-width:430px){.grid,.shortcuts{grid-template-columns:repeat(2,1fr)}}
"""

ADMIN_MENU = [
    ("MAIN", [("dash", "chart", "i6", "Dashboard"), ("users", "users", "i1", "Users"),
              ("sites", "globe", "i2", "সব Sites")]),
    ("PLAN", [("plans", "crown", "i1", "Plans"), ("plan-sales", "sales", "i4", "Plan Sales")]),
    ("DEPOSIT", [("deposits", "banknote", "i5", "Deposits"), ("auto-deposit", "bolt", "i3", "Auto Deposit"),
                 ("manual-deposit", "card", "i4", "Manual Deposit")]),
    ("SYSTEM", [("settings", "sliders", "i6", "Site Setting"), ("bot", "bot", "i2", "Mini Bot")]),
]
ADMIN_TITLES = {k: t for _, items in ADMIN_MENU for k, _, _, t in items}

def admin_page(c, tab, body, msg="", err=""):
    """Admin Panel সম্পূর্ণ আলাদা page: QuickPay dark blue+gold, side menu, member nav নেই।"""
    if tab == "deposit-set": tab = "auto-deposit"
    if tab not in ADMIN_TITLES: tab = "dash"
    menu = ""
    for group, items in ADMIN_MENU:
        menu += f'<div class=agroup>{group}</div>'
        for k, ic, cls, t in items:
            menu += f'<a class="{"act" if tab==k else ""}" href="/admin?tab={k}"><i class={cls}>{icon(ic,17)}</i>{t}</a>'
    name = esc(setting(c, "site_name"))
    return f"""<!doctype html><html lang=bn><head><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'><title>Admin Panel | {name}</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script><style>{ADMIN_CSS}</style></head><body>
<div class=scrim id=scrim onclick="toggleSide(0)"></div>
<aside class=aside id=aside><div class=abrand><div class=alogo>{icon("shield",22)}</div>
<div><b>{name}</b><span>ADMIN PANEL</span></div></div>{menu}
<div class=agroup>MEMBER</div><a href="/"><i class=i6>{icon("home",17)}</i>Member Panel</a></aside>
<div class=amain><div class=atop><button class=menuBtn onclick="toggleSide(1)">{icon("menu",20)}</button>
<h1>{esc(ADMIN_TITLES[tab])}</h1><span class=abadge>ADMIN</span></div>
<div class=acontent>{f'<div class=ok>{esc(msg)}</div>' if msg else ''}{f'<div class=err>{esc(err)}</div>' if err else ''}{body}</div></div>
<script>try{{var tg=window.Telegram&&Telegram.WebApp;if(tg){{tg.ready();tg.expand();}}}}catch(e){{}}
function toggleSide(o){{document.getElementById('aside').classList.toggle('open',!!o);
document.getElementById('scrim').classList.toggle('open',!!o);}}</script></body></html>"""

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send_html(self, html, code=200):
        b = html.encode(); self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("X-Content-Type-Options", "nosniff"); self.end_headers(); self.wfile.write(b)
    def send_bytes(self, b, ctype):
        self.send_response(200); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "public, max-age=86400"); self.end_headers(); self.wfile.write(b)
    def send_json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode(); self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def user(self):
        tok = ""
        for part in self.headers.get("Cookie", "").split(";"):
            if part.strip().startswith("token="): tok = part.strip()[6:]
        if not tok: return None
        c = db(); r = c.execute("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=?", (tok,)).fetchone(); c.close()
        return r
    def raw_body(self):
        n = int(self.headers.get("Content-Length", 0)); return self.rfile.read(n) if n else b""
    def form(self, raw=None):
        return {k: v[0] for k, v in parse_qs((raw if raw is not None else self.raw_body()).decode(errors="ignore")).items()}
    def redirect(self, to, cookie=None):
        self.send_response(302); self.send_header("Location", to)
        if cookie: self.send_header("Set-Cookie", cookie)
        self.end_headers()
    def need_login(self, c):
        return self.send_html(page(c, "Mini Bot", """<div class=card style="text-align:center;padding:30px 20px">
        <div class=avatar style="margin:auto;width:64px;height:64px">{icon("bot",32)}</div>
        <h2>Mini Bot থেকে খোলো</h2>
        <p class=small>এখানে কোনো Registration / Login নেই।<br>Telegram বটে /start দিলেই auto login হয়ে Member Panel খুলবে।</p>
        </div>"""))

    # ---------- GET ----------
    def do_GET(self):
        uq = urlparse(self.path); p = uq.path; q = {k: v[0] for k, v in parse_qs(uq.query).items()}
        c = db(); u = self.user()
        msg, err = q.get("msg", ""), q.get("err", "")
        if p in ("/img/bkash.png", "/img/nagad.jpg", "/img/rocket.jpg"):
            fn = {"bkash": "bkash-logo.b64", "nagad": "nagad-logo.b64", "rocket": "rocket-logo.b64"}[p.split("/")[2].split(".")[0]]
            fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", fn)
            try:
                data = base64.b64decode(open(fp).read())
                return self.send_bytes(data, "image/png" if p.endswith(".png") else "image/jpeg")
            except Exception:
                return self.send_html("404", 404)
        if p == "/health":
            return self.send_json({"ok": True, "service": "html-hosting", "db_on_volume": DATA == "/data",
                                   "bot_configured": bool(BOT_TOKEN), "public_url": bool(PUBLIC_URL)})
        if p.startswith("/s/"):
            sid = p[3:].strip("/")
            r = c.execute("""SELECT s.* FROM sites s JOIN users u ON u.id=s.user_id
                             WHERE s.id=? AND s.enabled=1 AND u.banned=0""", (sid,)).fetchone()
            if not r: return self.send_html(page(c, "Not found", "<div class=card><h2>লিংক পাওয়া যায়নি / বন্ধ আছে</h2></div>"), 404)
            c.execute("UPDATE sites SET views=views+1 WHERE id=?", (sid,)); c.commit()
            enc = base64.b64encode(r["html"].encode()).decode()
            html = f"""<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>
<title>{esc(r['name'])}</title></head><body><script>
document.addEventListener('contextmenu',e=>e.preventDefault());
document.addEventListener('keydown',e=>{{if(e.key=='F12'||(e.ctrlKey&&['u','U','s','S'].includes(e.key)))e.preventDefault()}});
var d=atob("{enc}");document.open();document.write(decodeURIComponent(escape(d)));document.close();</script></body></html>"""
            c.close(); return self.send_html(html)
        if p == "/logout": return self.redirect("/", "token=; Path=/; Max-Age=0; SameSite=Lax")
        if p in ("/", "/sites", "/create", "/deposit", "/profile", "/plan") and not u:
            if p == "/":
                plans = c.execute("SELECT * FROM plans WHERE enabled=1 ORDER BY price").fetchall()
                pcards = ""
                for pl in plans:
                    pcards += f"""<div class=plancard><div class=pname>{icon("crown",18)}{esc(pl['name'])}</div>
                    <div class=pprice>{money(pl['price'])}<span> / {pl['days']} দিন</span></div>
                    <div class=pfeat>{icon("check",16)}{'Unlimited' if not pl['site_limit'] else pl['site_limit']}টা সাইট hosting</div>
                    <div class=pfeat>{icon("check",16)}নিজের লিংক, কোডিং সার্ভারে</div></div>"""
                body = f"""<div class=hero><div class=lab>HTML Hosting</div><div class=amt style="font-size:27px">Plan কিনে HTML hosting করো</div>
                <div class=row><span class=wbtn>{icon("bot",18)}Mini Bot থেকে খোলো</span></div></div>
                <div class=grid><div class=stat><div class="ic i1">{icon("crown",19)}</div><b>Plan</b><span>কিনে hosting</span></div>
                <div class=stat><div class="ic i4">{icon("card",19)}</div><b>Manual</b><span>ডিপোজিট</span></div>
                <div class=stat><div class="ic i3">{icon("bolt",19)}</div><b>Auto</b><span>QuickPay ডিপোজিট</span></div></div>
                <h2>Plan গুলো</h2>{pcards or '<div class=card>Plan এখনো সেট হয়নি</div>'}
                <div class=card><h2>কীভাবে কাজ করে?</h2><p>১) Telegram বটে /start দাও — Registration লাগবে না, auto login<br>২) ডিপোজিট করে Plan কিনো<br>
                ৩) HTML paste/upload করে নিজের লিংক বানাও<br>৪) লিংক শেয়ার করো — কোডিং সার্ভারেই থাকবে</p></div>"""
                return self.send_html(page(c, "Home", body, msg=msg, err=err))
            return self.need_login(c)
        if p == "/":
            sites = c.execute("SELECT COUNT(*) n,COALESCE(SUM(views),0) v FROM sites WHERE user_id=?", (u["id"],)).fetchone()
            dep = c.execute("SELECT COALESCE(SUM(amount),0) t FROM deposits WHERE user_id=? AND credited=1", (u["id"],)).fetchone()["t"]
            pi = plan_info(c, u); adm = is_admin(u)
            can_host = adm or pi["active"]
            plan_stat = ("Admin" if adm else (f"{pi['days_left']} দিন" if pi["active"] and not pi["lifetime"]
                         else ("Lifetime" if pi["active"] else "নেই")))
            plan_sub = ("সব খোলা" if adm else (esc(pi["name"]) + " plan" if pi["active"] else "Plan কিনো"))
            if can_host:
                create_card = f"""<div class=card><div class=sec><div class="ic i1">{icon("plus",18)}</div><h3>নতুন সাইট তৈরি করুন</h3></div>
            <form method=post action=/create>
            <label>সাইটের নাম</label><input name=name required placeholder="যেমন: My Game Page">
            <div class=linkprev>{icon("link",16)} {esc((PUBLIC_URL or '').replace('https://',''))}/s/তোমার-লিংক</div>
            <div class=seg><button type=button class=act id=segUp onclick="segMode(1)">HTML ফাইল আপলোড</button>
            <button type=button id=segPaste onclick="segMode(0)">কোড পেস্ট করুন</button></div>
            <div class=upload id=upBox onclick="document.getElementById('f').click()"><b>{icon("upload",18)} index.html ফাইল দিন</b><span id=fname>ট্যাপ করে ফাইল সিলেক্ট করুন</span></div>
            <input type=file id=f accept=".html,.htm" style="display:none" onchange="var f=this.files[0];if(f){{document.getElementById('fname').textContent=f.name;f.text().then(t=>document.getElementById('html').value=t)}}">
            <textarea id=html name=html rows=7 required placeholder="এখানে HTML কোড পেস্ট করুন" style="display:none"></textarea>
            <button class=bigbtn>{icon("bolt",18)} লিংক তৈরি করুন</button></form></div>
            <script>function segMode(up){{document.getElementById('segUp').className=up?'act':'';document.getElementById('segPaste').className=up?'':'act';
            document.getElementById('upBox').style.display=up?'block':'none';document.getElementById('html').style.display=up?'none':'block';}}</script>"""
            else:
                create_card = f"""<div class=plancard hot><div class=pname>{icon("crown",18)}Hosting করতে Plan লাগবে</div>
            <p class=small style="color:#c9dbff">{'তোমার plan-এর মেয়াদ শেষ।' if pi['name'] else 'এখনো কোনো plan কেনা হয়নি।'} Plan কিনলেই HTML hosting করে নিজের লিংক বানাতে পারবে।</p>
            <a class="btn bigbtn" href=/plan>{icon("crown",18)} Plan দেখো ও কিনো</a></div>"""
            body = f"""<div class=hero><div class=lab>আমার ব্যালেন্স</div><div class=amt>{money(u['balance'])}</div>
            <div class=row><a class=wbtn href=/deposit>{icon("plus",17)}ডিপোজিট</a><a class=gbtn href=/plan>{icon("crown",17)}Plan</a></div></div>
            <div class=grid>
            <div class=stat><div class="ic i6">{icon("globe",19)}</div><b>{sites['n']}</b><span>মোট সাইট</span></div>
            <div class=stat><div class="ic i2">{icon("eye",19)}</div><b>{sites['v']:,}</b><span>মোট ভিউ</span></div>
            <div class=stat><div class="ic i1">{icon("crown",19)}</div><b>{plan_stat}</b><span>{plan_sub}</span></div></div>
            {create_card}"""
            return self.send_html(page(c, "Home", body, u, "home", msg=msg, err=err))
        if p == "/plan":
            pi = plan_info(c, u)
            n = c.execute("SELECT COUNT(*) n FROM sites WHERE user_id=?", (u["id"],)).fetchone()["n"]
            if is_admin(u):
                cur = f"""<div class=plancard hot><div class=pname>{icon("shield",18)}Admin</div>
                <div class=pprice style="font-size:24px">সব খোলা</div>
                <div class=pfeat>{icon("check",16)}Unlimited সাইট hosting, plan লাগবে না</div></div>"""
            elif pi["active"]:
                lim = pi["sites"]
                pct = min(100, int(n * 100 / lim)) if lim else 0
                cur = f"""<div class=plancard hot><div class=pname>{icon("crown",18)}আমার Plan — {esc(pi['name'])}</div>
                <div class=pprice style="font-size:25px">{'Lifetime' if pi['lifetime'] else str(pi['days_left']) + ' দিন বাকি'}</div>
                <div class=small>মেয়াদ: {fmt_date(pi['until'])} · সাইট: {n}/{'Unlimited' if not lim else lim}</div>
                {f'<div class=progress><i style="width:{pct}%"></i></div>' if lim else ''}
                <div class=pfeat>{icon("check",16)}Hosting চালু আছে</div></div>"""
            else:
                cur = f"""<div class=plancard><div class=pname>{icon("crown",18)}আমার Plan</div>
                <div class=pprice style="font-size:24px">{'মেয়াদ শেষ' if pi['name'] else 'Plan নেই'}</div>
                <div class=small>{esc(pi['name']) + ' plan-এর মেয়াদ শেষ, আবার কিনলে hosting চলবে।' if pi['name'] else 'নিচ থেকে plan কিনলেই hosting শুরু হবে।'} ব্যালেন্স: <b>{money(u['balance'])}</b></div></div>"""
            plans = c.execute("SELECT * FROM plans WHERE enabled=1 ORDER BY price").fetchall()
            cards = ""
            for idx, pl in enumerate(plans):
                afford = float(u["balance"] or 0) >= float(pl["price"] or 0)
                btn = (f'<form method=post action=/plan/buy/{pl["id"]}>' 
                       f'<button class=bigbtn>{icon("crown",18)} Plan কিনো — {money(pl["price"])}</button></form>') if afford else \
                      f'<a class="btn bigbtn btn2" href=/deposit>{icon("wallet",18)} ব্যালেন্স কম — আগে ডিপোজিট করো</a>' 
                cards += f"""<div class="plancard{' hot' if idx == 1 else ''}">
                <div class=pname>{icon("crown",18)}{esc(pl['name'])}</div>
                <div class=pprice>{money(pl['price'])}<span> / {pl['days']} দিন</span></div>
                <div class=pfeat>{icon("check",16)}{'Unlimited' if not pl['site_limit'] else pl['site_limit']}টা সাইট hosting</div>
                <div class=pfeat>{icon("check",16)}{pl['days']} দিন মেয়াদ{', মেয়াদ থাকলে দিন যোগ হবে' if pi['active'] else ''}</div>
                <div class=pfeat>{icon("check",16)}নিজের লিংক, কোডিং সার্ভারে থাকবে</div>
                {btn}</div>"""
            body = f"""<div class=hero><div class=lab>আমার ব্যালেন্স</div><div class=amt>{money(u['balance'])}</div>
            <div class=row><a class=wbtn href=/deposit>{icon("plus",17)}ডিপোজিট</a></div></div>
            {cur}<h2>Plan কিনো</h2>{cards or '<div class=card>Plan এখনো সেট হয়নি, Admin-কে বলো।</div>'}"""
            return self.send_html(page(c, "Plan", body, u, "plan", msg=msg, err=err))
        if p == "/sites":
            sites = c.execute("SELECT * FROM sites WHERE user_id=? ORDER BY created DESC", (u["id"],)).fetchall()
            items = ""
            for s in sites:
                link = (PUBLIC_URL or "") + f"/s/{s['id']}"
                items += f"""<div class=card><div class=row><b>{esc(s['name'])}</b>
                <span class="badge {'on' if s['enabled'] else 'off'}">{'ON' if s['enabled'] else 'OFF'}</span>
                <span class=small>{icon("eye",15)} {s['views']}</span></div>
                <div class=mono><a href=/s/{s['id']} target=_blank>{esc(link)}</a></div>
                <div class=row><button class=btn2 onclick="copyTxt('{esc(link)}')">{icon("copy",16)}Copy Link</button>
                <a class="btn btng" href=/edit/{s['id']}>{icon("edit",16)}Edit</a>
                <a class="btn btns" href=/toggle/{s['id']}>{'OFF করো' if s['enabled'] else 'ON করো'}</a>
                <a class="btn btnr" href=/delete/{s['id']} onclick="return confirm('Delete hobe?')">{icon("trash",16)}Delete</a></div></div>"""
            return self.send_html(page(c, "My Sites", "<h2>আমার সাইট</h2>" + (items or "<div class=card>এখনো সাইট নেই। <a href=/create>তৈরি করো</a></div>"), u, "sites", msg=msg, err=err))
        if p == "/create" or p.startswith("/edit/"):
            s = None
            if p.startswith("/edit/"):
                s = c.execute("SELECT * FROM sites WHERE id=? AND user_id=?", (p[6:], u["id"])).fetchone()
                if not s: return self.redirect("/sites?err=" + quote("সাইট পাওয়া যায়নি"))
            if not s and not is_admin(u):
                pi = plan_info(c, u)
                if not pi["active"]:
                    return self.redirect("/plan?err=" + quote("Hosting করতে আগে Plan কিনো"))
                n = c.execute("SELECT COUNT(*) n FROM sites WHERE user_id=?", (u["id"],)).fetchone()["n"]
                if pi["sites"] and n >= pi["sites"]:
                    return self.redirect("/plan?err=" + quote(f"তোমার plan-এ {pi['sites']}টা সাইটের limit শেষ, বড় plan কিনো"))
            body = f"""<div class=card><h2>{'Edit' if s else 'নতুন লিংক'}</h2>
            {'' if s else f"<p class=small>Plan: <b>{'Admin' if is_admin(u) else esc(plan_info(c,u)['name'])}</b> · ব্যালেন্স: <b>{money(u['balance'])}</b></p>"}
            <form method=post action={'/edit/'+s['id'] if s else '/create'}>
            <label>Page name</label><input name=name value="{esc(s['name']) if s else ''}" required>
            <label>HTML file upload (চাইলে)</label><input type=file accept=".html,.htm" onchange="var f=this.files[0];if(f)f.text().then(t=>document.getElementById('html').value=t)">
            <label>HTML code</label><textarea id=html name=html rows=9 required placeholder='&lt;html&gt;...'>{esc(s['html']) if s else ''}</textarea>
            <button class=bigbtn>{icon("check" if s else "bolt",18)} {'Save' if s else 'লিংক তৈরি করুন'}</button></form></div>"""
            return self.send_html(page(c, "Create", body, u, "create", msg=msg, err=err))
        if p.startswith("/toggle/") or p.startswith("/delete/"):
            act, sid = p.strip("/").split("/", 1)
            if act == "toggle": c.execute("UPDATE sites SET enabled=1-enabled WHERE id=? AND user_id=?", (sid, u["id"]))
            else: c.execute("DELETE FROM sites WHERE id=? AND user_id=?", (sid, u["id"]))
            c.commit(); c.close(); return self.redirect("/sites?msg=" + quote("হয়ে গেছে"))
        if p == "/deposit":
            deps = c.execute("SELECT * FROM deposits WHERE user_id=? ORDER BY id DESC LIMIT 30", (u["id"],)).fetchall()
            nums = ""
            for m in ("bkash", "nagad", "rocket"):
                num = setting(c, m + "_number")
                nums += f"""<div class='paycard pay-{m}'>{pay_logo(m)}<div style="flex:1"><b>{m.title()}</b>
                <div class=mono>{esc(num) or 'নম্বর সেট করা নেই'}</div></div>
                <button class=btns onclick="copyTxt('{esc(num)}')">{icon("copy",15)}Copy</button></div>"""
            logo_row = "".join(pay_logo(m, "paylogo-sm") for m in ("bkash", "nagad", "rocket"))
            hist = ""
            for d in deps:
                badge = "on" if d["status"] in ("paid", "approved") else ("pend" if d["status"] == "pending" else "off")
                verify = f'<a class="btn btn3" href=/deposit/verify/{d["id"]}>VERIFY</a>' if d["kind"] == "auto" and d["status"] == "pending" else ""
                hist += f"""<div class=card><div class=row>{pay_logo(d['method'] if d['method'] in PAY_LOGOS else 'bkash', 'paylogo-sm')}
                <b>{money(d['amount'])}</b> · {esc(d['kind'])} · {esc(d['method'])}
                <span class="badge {badge}">{esc(d['status'])}</span></div>
                <div class=small>#{d['id']} {esc(d['trx_id'] or '')}</div>{verify}</div>"""
            auto_card = f"""<div class=card><div class=sec><div class="ic i3">{icon("bolt",18)}</div><h3>Auto Deposit (QuickPay)</h3></div>
            <div class=row style="margin:4px 0 10px">{logo_row}</div>
            <form method=post action=/deposit/auto>
            <label>Amount (৳)</label><input name=amount type=number step=any required>
            <label>Method</label><select name=method><option value=bkash>bKash</option><option value=nagad>Nagad</option><option value=rocket>Rocket</option></select>
            <button class=bigbtn>{icon("bolt",18)} Pay Now — Payment Link বানাও</button></form></div>""" if setting(c, 'auto_on') == '1' else '<div class=card>Auto deposit এখন বন্ধ আছে।</div>'
            manual_card = f"""<div class=card><div class=sec><div class="ic i4">{icon("card",18)}</div><h3>Manual Deposit</h3></div>
            <p class=small>নিচের নম্বরে টাকা পাঠিয়ে TrxID দাও। Admin approve করলে ব্যালেন্স যোগ হবে।</p>{nums}
            <form method=post action=/deposit/manual><label>Amount (৳)</label><input name=amount type=number step=any required>
            <label>Method</label><select name=method><option value=bkash>bKash</option><option value=nagad>Nagad</option><option value=rocket>Rocket</option></select>
            <label>TrxID</label><input name=trx_id required><button class=bigbtn>{icon("check",18)} Submit</button></form></div>""" if setting(c, 'manual_on') == '1' else '<div class=card>Manual deposit এখন বন্ধ আছে।</div>'
            body = f"""<div class=hero><div class=lab>বর্তমান ব্যালেন্স</div><div class=amt>{money(u['balance'])}</div>
            <div class=row><a class=gbtn href=/plan>{icon("crown",17)}Plan কিনো</a></div></div>
            {auto_card}{manual_card}
            <h3>Deposit History</h3>{hist or '<div class=card>এখনো deposit নেই</div>'}"""
            return self.send_html(page(c, "Deposit", body, u, "deposit", msg=msg, err=err))
        if p.startswith("/deposit/verify/"):
            if not u: return self.need_login(c)
            return self.auto_verify(c, u, int(p.rsplit("/", 1)[1]))
        if p == "/profile":
            n = c.execute("SELECT COUNT(*) n FROM sites WHERE user_id=?", (u["id"],)).fetchone()["n"]
            pi = plan_info(c, u)
            if is_admin(u):
                plan_line = "Admin — সব খোলা, plan লাগবে না"
            elif pi["active"]:
                plan_line = f"{esc(pi['name'])} plan · {'Lifetime' if pi['lifetime'] else str(pi['days_left']) + ' দিন বাকি'} · সাইট {n}/{'Unlimited' if not pi['sites'] else pi['sites']}"
            else:
                plan_line = "Plan নেই — hosting করতে plan কিনো" if not pi["name"] else f"{esc(pi['name'])} plan-এর মেয়াদ শেষ"
            body = f"""<div class=card style="text-align:center">
            <div class=avatar style="margin:auto;width:70px;height:70px;font-size:30px">{esc((u['name'] or 'M')[:1].upper())}</div>
            <h2>{esc(u['name'] or 'Member')}</h2><div class=sub>ID: {esc(u['telegram_id'] or u['id'])}</div></div>
            <div class=hero><div class=lab>আমার ব্যালেন্স</div><div class=amt>{money(u['balance'])}</div>
            <div class=row><a class=wbtn href=/deposit>{icon("plus",17)}ডিপোজিট</a><a class=gbtn href=/sites>{icon("globe",17)}আমার সাইট ({n})</a></div></div>
            <div class=plancard><div class=pname>{icon("crown",18)}আমার Plan</div>
            <p class=small style="color:#c9dbff">{plan_line}</p>
            <a class="btn bigbtn" href=/plan>{icon("crown",18)} Plan দেখো / কিনো</a></div>
"""
            return self.send_html(page(c, "Profile", body, u, "profile", msg=msg, err=err))
        if p == "/admin":
            if not is_admin(u):
                return self.send_html(page(c, "Admin", "<div class=card><h2>শুধু Admin ঢুকতে পারবে</h2><p class=small>Mini bot থেকে /admin দিলে Admin Telegram ID মিললেই Panel খুলবে।</p></div>", u, "admin"), 403)
            tab = q.get("tab", "dash"); return self.send_html(admin_page(c, tab, self.admin_body(c, tab), msg=msg, err=err))
        m = re.match(r"^/admin/(ban|del-user|toggle-site|del-site|dep-approve|dep-reject|plan-delete)/(.+)$", p)
        if m:
            if not is_admin(u): return self.send_html("403", 403)
            act, ident = m.groups()
            if act == "plan-delete": c.execute("DELETE FROM plans WHERE id=?", (ident,))
            if act == "ban": c.execute("UPDATE users SET banned=1-banned WHERE id=? AND (telegram_id IS NULL OR telegram_id!=?)", (ident, str(ADMIN_TG_ID)))
            elif act == "del-user":
                c.execute("DELETE FROM sites WHERE user_id=?", (ident,))
                c.execute("DELETE FROM deposits WHERE user_id=?", (ident,))
                c.execute("DELETE FROM sessions WHERE user_id=?", (ident,))
                c.execute("DELETE FROM users WHERE id=? AND (telegram_id IS NULL OR telegram_id!=?)", (ident, str(ADMIN_TG_ID)))
            elif act == "toggle-site": c.execute("UPDATE sites SET enabled=1-enabled WHERE id=?", (ident,))
            elif act == "del-site": c.execute("DELETE FROM sites WHERE id=?", (ident,))
            elif act == "dep-approve": credit_once(c, int(ident), "approved")
            elif act == "dep-reject": c.execute("UPDATE deposits SET status='rejected' WHERE id=? AND credited=0", (ident,))
            c.commit(); c.close()
            tab = {"ban": "users", "del-user": "users", "toggle-site": "sites", "del-site": "sites", "plan-delete": "plans"}.get(act, "deposits")
            return self.redirect(f"/admin?tab={tab}&msg=" + quote("হয়ে গেছে"))
        return self.send_html(page(c, "404", "<div class=card><h2>404 — পেজ নেই</h2></div>", u), 404)

    def admin_body(self, c, tab):
        if tab == "users":
            plan_opts = "".join(f'<option value={pl["id"]}>{esc(pl["name"])} — {money(pl["price"])} / {pl["days"]} দিন</option>'
                                for pl in c.execute("SELECT * FROM plans ORDER BY price").fetchall())
            rows = ""
            for usr in c.execute("SELECT * FROM users ORDER BY id DESC").fetchall():
                n = c.execute("SELECT COUNT(*) n FROM sites WHERE user_id=?", (usr["id"],)).fetchone()["n"]
                upi = plan_info(c, usr)
                plan_txt = (f"{esc(upi['name'])} ({'Lifetime' if upi['lifetime'] else str(upi['days_left']) + ' দিন বাকি'})"
                            if upi["active"] else ("মেয়াদ শেষ" if upi["name"] else "Plan নেই"))
                rows += f"""<div class=card><b>{esc(usr['name'] or usr['email'])}</b> <span class=small>{esc(usr['email'])}</span>
                {'<span class="badge off">BANNED</span>' if usr['banned'] else ''}
                <div class=small>ব্যালেন্স {money(usr['balance'])} · সাইট {n} · TG {esc(usr['telegram_id'] or '-')}</div>
                <div class=small>Plan: <b>{plan_txt}</b></div>
                <form method=post action=/admin/give-plan class=row><input type=hidden name=user_id value={usr['id']}>
                <select name=plan_id style="width:auto;flex:1;min-width:170px">{plan_opts}</select>
                <button class=btng>{icon("crown",16)}Plan দাও (free)</button></form>
                <form method=post action=/admin/balance class=row><input type=hidden name=user_id value={usr['id']}>
                <input name=amount type=number step=any placeholder='৳ পরিমাণ' style="width:130px" required>
                <button name=act value=add class=btn3>যোগ</button><button name=act value=cut class=btnr>কাটো</button>
                <button name=act value=set class=btn2>Set</button></form>
                <div class=row><a class="btn btng" href=/admin/ban/{usr['id']}>{'Unban' if usr['banned'] else 'Ban'}</a>
                <a class="btn btnr" href=/admin/del-user/{usr['id']} onclick="return confirm('User + sob site delete hobe?')">Delete User</a></div></div>"""
            return "<h2>Users</h2>" + rows
        if tab == "sites":
            rows = ""
            for s in c.execute("SELECT s.*,u.email FROM sites s JOIN users u ON u.id=s.user_id ORDER BY s.created DESC").fetchall():
                rows += f"""<div class=card><b>{esc(s['name'])}</b> <span class="badge {'on' if s['enabled'] else 'off'}">{'ON' if s['enabled'] else 'OFF'}</span>
                <div class=small>/s/{s['id']} · {esc(s['email'])} · views {s['views']}</div>
                <div class=row><a class="btn btn2" href=/s/{s['id']} target=_blank>খোলো</a>
                <a class="btn btng" href=/admin/toggle-site/{s['id']}>ON/OFF</a>
                <a class="btn btnr" href=/admin/del-site/{s['id']} onclick="return confirm('Delete hobe?')">Delete</a></div></div>"""
            return "<h2>সব Sites</h2>" + (rows or "<div class=card>সাইট নেই</div>")
        if tab == "deposits":
            rows = ""
            for d in c.execute("SELECT d.*,u.email FROM deposits d JOIN users u ON u.id=d.user_id ORDER BY d.id DESC LIMIT 100").fetchall():
                badge = "on" if d["status"] in ("paid", "approved") else ("pend" if d["status"] == "pending" else "off")
                act = ""
                if d["status"] == "pending":
                    act = f"""<div class=row><a class="btn btn3" href=/admin/dep-approve/{d['id']}>Approve</a>
                    <a class="btn btnr" href=/admin/dep-reject/{d['id']}>Reject</a></div>"""
                rows += f"""<div class=card><div class=row>{pay_logo(d['method'] if d['method'] in PAY_LOGOS else 'bkash', 'paylogo-sm')}<b>{money(d['amount'])}</b> · {esc(d['kind'])} · {esc(d['method'])}
                <span class="badge {badge}">{esc(d['status'])}</span></div>
                <div class=small>#{d['id']} · {esc(d['email'])} · TrxID {esc(d['trx_id'] or '-')}</div>{act}</div>"""
            return "<h2>Deposits</h2>" + (rows or "<div class=card>Deposit নেই</div>")
        if tab in ("deposit-set", "auto-deposit"):
            key = setting(c, "quickpay_brand_key")
            return f"""<div class=card><h2>Auto Deposit (QuickPay)</h2>
            <form method=post action=/admin/deposit-settings><input type=hidden name=tab value=auto-deposit>
            <div class=switch><label>Auto Deposit ON</label><input type=checkbox name=auto_on {'checked' if setting(c,'auto_on')=='1' else ''}></div>
            <label>QuickPay Brand Key (SMS Secret না) — {'সেট আছে ••••'+esc(key[-4:]) if key else 'সেট নেই'}</label>
            <input name=brand_key placeholder="নতুন Brand Key বসালে যাচাই করে সেভ হবে">
            <label>Minimum deposit (৳)</label><input name=deposit_min type=number step=any value="{esc(setting(c,'deposit_min'))}">
            <label>Maximum deposit (৳)</label><input name=deposit_max type=number step=any value="{esc(setting(c,'deposit_max'))}">
            <button>Save</button> <button class=btn2 formaction=/admin/check-key>CHECK BRAND KEY</button></form>
            <p class=small>Callback URL: <span class=mono>{esc(PUBLIC_URL)}/quickpay/callback</span></p></div>"""
        if tab == "manual-deposit":
            logo_row = "".join(pay_logo(m, "paylogo-sm") for m in ("bkash", "nagad", "rocket"))
            return f"""<div class=card><h2>Manual Deposit</h2><div class=row style="margin:6px 0">{logo_row}</div>
            <form method=post action=/admin/deposit-settings><input type=hidden name=tab value=manual-deposit>
            <div class=switch><label>Manual Deposit ON</label><input type=checkbox name=manual_on {'checked' if setting(c,'manual_on')=='1' else ''}></div>
            <label>bKash number</label><input name=bkash_number value="{esc(setting(c,'bkash_number'))}">
            <label>Nagad number</label><input name=nagad_number value="{esc(setting(c,'nagad_number'))}">
            <label>Rocket number</label><input name=rocket_number value="{esc(setting(c,'rocket_number'))}">
            <button class=bigbtn>Save</button></form></div>"""
        if tab == "plans":
            rows = ""
            for pl in c.execute("SELECT * FROM plans ORDER BY price").fetchall():
                sold = c.execute("SELECT COUNT(*) n FROM plan_sales WHERE plan_id=?", (pl["id"],)).fetchone()["n"]
                rows += f"""<div class=card><div class=row><b>{esc(pl['name'])}</b>
                <span class="badge {'on' if pl['enabled'] else 'off'}">{'ON' if pl['enabled'] else 'OFF'}</span>
                <span class=small>বিক্রি {sold}টা</span></div>
                <form method=post action=/admin/plan-save><input type=hidden name=plan_id value={pl['id']}>
                <label>Plan name</label><input name=name value="{esc(pl['name'])}" required>
                <div class=row><div style="flex:1;min-width:120px"><label>Price (৳)</label>
                <input name=price type=number step=any value="{esc(pl['price'])}" required></div>
                <div style="flex:1;min-width:110px"><label>Days (মেয়াদ)</label>
                <input name=days type=number value="{esc(pl['days'])}" required></div>
                <div style="flex:1;min-width:130px"><label>Site limit (0 = Unlimited)</label>
                <input name=site_limit type=number value="{esc(pl['site_limit'])}" required></div></div>
                <div class=switch><label>Plan ON (member দেখবে)</label>
                <input type=checkbox name=enabled {'checked' if pl['enabled'] else ''}></div>
                <button>{icon("check",16)}Save</button>
                <a class="btn btnr" href=/admin/plan-delete/{pl['id']} onclick="return confirm('Plan delete hobe?')">{icon("trash",16)}Delete</a>
                </form></div>"""
            return f"""<h2>Plans</h2>
            <div class=card><h3>নতুন Plan তৈরি</h3>
            <form method=post action=/admin/plan-save>
            <label>Plan name</label><input name=name required placeholder="যেমন: Starter">
            <div class=row><div style="flex:1;min-width:120px"><label>Price (৳)</label>
            <input name=price type=number step=any required placeholder="50"></div>
            <div style="flex:1;min-width:110px"><label>Days (মেয়াদ)</label>
            <input name=days type=number required placeholder="30"></div>
            <div style="flex:1;min-width:130px"><label>Site limit (0 = Unlimited)</label>
            <input name=site_limit type=number required placeholder="5"></div></div>
            <div class=switch><label>Plan ON (member দেখবে)</label><input type=checkbox name=enabled checked></div>
            <button class=bigbtn>{icon("plus",17)} Plan তৈরি করো</button></form>
            <p class=small>Member ব্যালেন্স দিয়ে plan কিনবে, তারপর hosting করতে পারবে। মেয়াদ থাকা অবস্থায় আবার কিনলে দিন যোগ হবে।</p></div>
            {rows or '<div class=card>Plan নেই</div>'}"""
        if tab == "plan-sales":
            rows = ""
            for r in c.execute("""SELECT ps.*,u.email,u.name uname FROM plan_sales ps
                                  JOIN users u ON u.id=ps.user_id ORDER BY ps.id DESC LIMIT 100""").fetchall():
                rows += f"""<div class=card><b>{esc(r['plan_name'])}</b> · {money(r['price'])}
                <div class=small>#{r['id']} · {esc(r['uname'] or r['email'])} · {r['days']} দিন ·
                {'Unlimited' if not r['site_limit'] else r['site_limit']} সাইট · {fmt_date(r['created'])}</div></div>"""
            tot = c.execute("SELECT COALESCE(SUM(price),0) t,COUNT(*) n FROM plan_sales").fetchone()
            return f"""<h2>Plan Sales</h2><div class=grid>
            <div class=stat><div class="ic i1">{icon("crown",18)}</div><b>{tot['n']}</b><span>মোট plan বিক্রি</span></div>
            <div class=stat><div class="ic i3">{icon("banknote",18)}</div><b>{money(tot['t'])}</b><span>মোট plan আয়</span></div>
            <div class=stat><div class="ic i6">{icon("users",18)}</div><b>{c.execute("SELECT COUNT(*) n FROM users WHERE plan_id IS NOT NULL AND (plan_until=0 OR plan_until>?)", (int(time.time()),)).fetchone()['n']}</b><span>Active plan member</span></div></div>
            {rows or '<div class=card>এখনো plan বিক্রি হয়নি</div>'}"""
        if tab == "settings":
            return f"""<h2>Site Setting</h2><div class=card><form method=post action=/admin/settings>
            <label>Site name</label><input name=site_name value="{esc(setting(c,'site_name'))}">
            <label>Welcome line</label><input name=welcome value="{esc(setting(c,'welcome'))}">
            <label>Announcement (সবার উপরে দেখাবে)</label><input name=announcement value="{esc(setting(c,'announcement'))}">
            <label>HTML max size (KB)</label><input name=max_html_kb type=number value="{esc(setting(c,'max_html_kb'))}">
            <div class=switch><label>Maintenance ON (member কাজ বন্ধ)</label>
            <input type=checkbox name=maintenance {'checked' if setting(c,'maintenance')=='1' else ''}></div>
            <button>Save</button></form></div>"""
        if tab == "bot":
            return f"""<h2>Mini Bot</h2><div class=card>
            <p>Bot token: <b>{'সেট আছে' if BOT_TOKEN else 'সেট নেই — Railway env BOT_TOKEN দাও'}</b><br>
            Public URL: <b>{esc(PUBLIC_URL) or 'সেট নেই — Railway env PUBLIC_URL দাও'}</b><br>
            Admin Telegram ID: <b>{esc(ADMIN_TG_ID)}</b></p>
            <p class=small>Command: /start /app /create /sites /plan /deposit /balance /admin — প্রতিটা command নতুন page খুলবে।
            Admin Panel শুধু Admin Telegram ID থেকে খুলবে।</p></div>"""
        st = c.execute("""SELECT (SELECT COUNT(*) FROM users) users,(SELECT COUNT(*) FROM sites) sites,
            (SELECT COALESCE(SUM(views),0) FROM sites) views,(SELECT COALESCE(SUM(balance),0) FROM users) bal,
            (SELECT COUNT(*) FROM deposits WHERE status='pending') pend,
            (SELECT COALESCE(SUM(amount),0) FROM deposits WHERE credited=1) dep,
            (SELECT COALESCE(SUM(price),0) FROM plan_sales) psale,
            (SELECT COUNT(*) FROM plan_sales) psalen""").fetchone()
        active_plan = c.execute("SELECT COUNT(*) n FROM users WHERE plan_id IS NOT NULL AND (plan_until=0 OR plan_until>?)",
                                (int(time.time()),)).fetchone()["n"]
        return f"""<h2>Dashboard</h2><div class=grid>
        <div class=stat><div class="ic i6">{icon("users",18)}</div><b>{st['users']}</b><span>Users</span></div>
        <div class=stat><div class="ic i2">{icon("globe",18)}</div><b>{st['sites']}</b><span>Sites</span></div>
        <div class=stat><div class="ic i2">{icon("eye",18)}</div><b>{st['views']:,}</b><span>Views</span></div></div>
        <div class=grid>
        <div class=stat><div class="ic i1">{icon("crown",18)}</div><b>{active_plan}</b><span>Active plan member</span></div>
        <div class=stat><div class="ic i4">{icon("sales",18)}</div><b>{money(st['psale'])}</b><span>Plan বিক্রি ({st['psalen']}টা)</span></div>
        <div class=stat><div class="ic i5">{icon("banknote",18)}</div><b>{money(st['dep'])}</b><span>মোট deposit</span></div></div>
        <div class=grid>
        <div class=stat><div class="ic i3">{icon("wallet",18)}</div><b>{money(st['bal'])}</b><span>Member balance</span></div>
        <div class=stat><div class="ic i4">{icon("clock",18)}</div><b>{st['pend']}</b><span>Pending deposit</span></div>
        <div class=stat><div class="ic i6">{icon("layers",18)}</div><b>{c.execute("SELECT COUNT(*) n FROM plans WHERE enabled=1").fetchone()['n']}</b><span>চালু Plan</span></div></div>
        <div class=card><h3>Quick Control</h3><form method=post action=/admin/quick>
        <div class=switch><label>Auto Deposit (QuickPay)</label><input type=checkbox name=auto_on {'checked' if setting(c,'auto_on')=='1' else ''}></div>
        <div class=switch><label>Manual Deposit</label><input type=checkbox name=manual_on {'checked' if setting(c,'manual_on')=='1' else ''}></div>
        <div class=switch><label>Maintenance (member কাজ বন্ধ)</label><input type=checkbox name=maintenance {'checked' if setting(c,'maintenance')=='1' else ''}></div>
        <button class=bigbtn>Save</button></form></div>
        <div class=shortcuts>
        <a href="/admin?tab=users"><i class=i1>{icon("users",19)}</i>Users</a>
        <a href="/admin?tab=sites"><i class=i2>{icon("globe",19)}</i>সব Sites</a>
        <a href="/admin?tab=plans"><i class=i1>{icon("crown",19)}</i>Plans</a>
        <a href="/admin?tab=plan-sales"><i class=i4>{icon("sales",19)}</i>Plan Sales</a>
        <a href="/admin?tab=deposits"><i class=i5>{icon("banknote",19)}</i>Deposits</a>
        <a href="/admin?tab=auto-deposit"><i class=i3>{icon("bolt",19)}</i>Auto Deposit</a>
        <a href="/admin?tab=manual-deposit"><i class=i4>{icon("card",19)}</i>Manual Deposit</a>
        <a href="/admin?tab=settings"><i class=i6>{icon("sliders",19)}</i>Site Setting</a>
        <a href="/admin?tab=bot"><i class=i2>{icon("bot",19)}</i>Mini Bot</a></div>"""

    def auto_verify(self, c, u, dep_id):
        d = c.execute("SELECT * FROM deposits WHERE id=? AND user_id=?", (dep_id, u["id"])).fetchone()
        if not d or d["kind"] != "auto": return self.redirect("/deposit?err=" + quote("Deposit পাওয়া যায়নি"))
        if d["credited"]: return self.redirect("/deposit?msg=" + quote("আগেই credit হয়েছে"))
        key = setting(c, "quickpay_brand_key")
        if not key or not d["payment_id"]: return self.redirect("/deposit?err=" + quote("Auto deposit এখন কাজ করছে না"))
        code, r = qp_call("/api/payment/verify", key, {"payment_id": d["payment_id"]})
        if r.get("status") == "paid" and float(r.get("amount", 0)) == float(d["amount"]):
            credit_once(c, dep_id, "paid"); c.commit(); c.close()
            return self.redirect("/deposit?msg=" + quote(f"Deposit সফল, {money(d['amount'])} যোগ হয়েছে"))
        c.close()
        return self.redirect("/deposit?err=" + quote(r.get("msg") or "এখনো payment মেলেনি, কিছুক্ষণ পরে আবার VERIFY করো"))

    # ---------- POST ----------
    def do_POST(self):
        p = urlparse(self.path).path; raw = self.raw_body(); c = db(); u = self.user()
        if p == "/quickpay/callback":
            key = setting(c, "quickpay_brand_key")
            sig = self.headers.get("X-QuickPay-Signature", "")
            expect = "sha256=" + hmac.new(key.encode(), raw, hashlib.sha256).hexdigest() if key else ""
            if not key or not hmac.compare_digest(sig, expect):
                return self.send_json({"ok": False, "msg": "bad signature"}, 401)
            try: data = json.loads(raw.decode())
            except Exception: return self.send_json({"ok": False}, 400)
            meta = data.get("metadata") or {}
            d = c.execute("SELECT * FROM deposits WHERE id=? AND payment_id=?",
                          (meta.get("deposit_id"), data.get("payment_id"))).fetchone()
            if d and data.get("status") == "paid" and float(data.get("amount", 0)) == float(d["amount"]) \
               and str(meta.get("user_id")) == str(d["user_id"]):
                credit_once(c, d["id"], "paid"); c.commit()
            c.close(); return self.send_json({"ok": True})
        if p == "/api/tg-login":
            if not BOT_TOKEN: return self.send_json({"ok": False, "msg": "bot token nai"})
            try: init = json.loads(raw.decode()).get("initData", "")
            except Exception: init = ""
            pairs = dict(x.split("=", 1) for x in init.split("&") if "=" in x)
            from urllib.parse import unquote
            pairs = {k: unquote(v) for k, v in pairs.items()}
            got = pairs.pop("hash", "")
            check = "\n".join(f"{k}={pairs[k]}" for k in sorted(pairs))
            secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
            calc = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
            if not got or not hmac.compare_digest(got, calc):
                return self.send_json({"ok": False, "msg": "initData bhul"}, 401)
            try: tg = json.loads(pairs.get("user", "{}"))
            except Exception: tg = {}
            if not tg.get("id"): return self.send_json({"ok": False}, 400)
            email = f"tg{tg['id']}@telegram.local"
            r = c.execute("SELECT * FROM users WHERE telegram_id=?", (str(tg["id"]),)).fetchone()
            if not r:
                c.execute("INSERT INTO users(email,pass,created,telegram_id,name) VALUES(?,?,?,?,?)",
                          (email, hashpw(secrets.token_hex(16)), int(time.time()), str(tg["id"]),
                           (tg.get("first_name", "") + " " + tg.get("last_name", "")).strip()))
                c.commit(); r = c.execute("SELECT * FROM users WHERE telegram_id=?", (str(tg["id"]),)).fetchone()
            if r["banned"]: return self.send_json({"ok": False, "msg": "banned"}, 403)
            tok = secrets.token_hex(24)
            c.execute("INSERT INTO sessions VALUES(?,?,?)", (tok, r["id"], int(time.time()))); c.commit(); c.close()
            b = json.dumps({"ok": True}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Set-Cookie", f"token={tok}; Path=/; HttpOnly; SameSite=Lax")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        f = self.form(raw)
        if p in ("/login", "/register"):
            return self.redirect("/?err=" + quote("Registration/Login নেই — Mini Bot থেকে /start দাও"))
        if not u: return self.redirect("/?err=" + quote("Mini Bot থেকে /start দিয়ে খোলো"))
        maint = setting(c, "maintenance") == "1" and not is_admin(u)
        if p == "/create" or p.startswith("/edit/"):
            if maint: return self.redirect("/create?err=" + quote("Maintenance চলছে, পরে চেষ্টা করো"))
            html_code = f.get("html", ""); name = re.sub(r"[<>]", "", f.get("name", "Page"))[:80] or "Page"
            maxkb = int(float(setting(c, "max_html_kb") or 512))
            if len(html_code.encode()) > maxkb * 1024:
                return self.redirect("/create?err=" + quote(f"HTML {maxkb}KB-এর বেশি হবে না"))
            if p.startswith("/edit/"):
                c.execute("UPDATE sites SET name=?,html=? WHERE id=? AND user_id=?", (name, html_code, p[6:], u["id"]))
                c.commit(); c.close(); return self.redirect("/sites?msg=" + quote("Save হয়েছে"))
            if not is_admin(u):
                pi = plan_info(c, u)
                if not pi["active"]:
                    c.close(); return self.redirect("/plan?err=" + quote("Hosting করতে আগে Plan কিনো"))
                n = c.execute("SELECT COUNT(*) n FROM sites WHERE user_id=?", (u["id"],)).fetchone()["n"]
                if pi["sites"] and n >= pi["sites"]:
                    c.close(); return self.redirect("/plan?err=" + quote(f"তোমার plan-এ {pi['sites']}টা সাইটের limit শেষ, বড় plan কিনো"))
            sid = secrets.token_hex(4)
            while c.execute("SELECT id FROM sites WHERE id=?", (sid,)).fetchone(): sid = secrets.token_hex(4)
            c.execute("INSERT INTO sites(id,user_id,name,html,created) VALUES(?,?,?,?,?)", (sid, u["id"], name, html_code, int(time.time())))
            c.commit(); c.close()
            return self.redirect("/sites?msg=" + quote(f"লিংক তৈরি: /s/{sid}"))
        if p.startswith("/plan/buy/"):
            if maint: return self.redirect("/plan?err=" + quote("Maintenance চলছে"))
            pl = c.execute("SELECT * FROM plans WHERE id=? AND enabled=1", (p.rsplit("/", 1)[1],)).fetchone()
            if not pl: c.close(); return self.redirect("/plan?err=" + quote("Plan পাওয়া যায়নি"))
            price = float(pl["price"] or 0)
            cur = c.execute("UPDATE users SET balance=balance-? WHERE id=? AND balance>=?", (price, u["id"], price))
            if not cur.rowcount:
                c.close(); return self.redirect("/deposit?err=" + quote(f"ব্যালেন্স কম, {pl['name']} plan-এর দাম {money(price)} — আগে ডিপোজিট করো"))
            now = int(time.time())
            base = max(now, u["plan_until"] or 0) if plan_info(c, u)["active"] and u["plan_until"] else now
            until = 0 if not pl["days"] else base + int(pl["days"]) * 86400
            c.execute("UPDATE users SET plan_id=?,plan_name=?,plan_until=?,plan_sites=? WHERE id=?",
                      (pl["id"], pl["name"], until, pl["site_limit"], u["id"]))
            c.execute("INSERT INTO plan_sales(user_id,plan_id,plan_name,price,days,site_limit,created) VALUES(?,?,?,?,?,?,?)",
                      (u["id"], pl["id"], pl["name"], price, pl["days"], pl["site_limit"], now))
            c.commit(); c.close()
            return self.redirect("/plan?msg=" + quote(f"{pl['name']} plan চালু হয়েছে, এখন hosting করতে পারবে"))
        if p in ("/deposit/manual", "/deposit/auto"):
            if maint: return self.redirect("/deposit?err=" + quote("Maintenance চলছে"))
            try: amount = float(str(f.get("amount", "0")).replace(",", ""))
            except Exception: amount = 0
            method = f.get("method", "bkash")
            if method not in ("bkash", "nagad", "rocket"): method = "bkash"
            lo, hi = float(setting(c, "deposit_min") or 0), float(setting(c, "deposit_max") or 0)
            if amount < lo or (hi and amount > hi):
                return self.redirect("/deposit?err=" + quote(f"Deposit {money(lo)} থেকে {money(hi)}-এর মধ্যে দাও"))
            if p == "/deposit/manual":
                if setting(c, "manual_on") != "1": return self.redirect("/deposit?err=" + quote("Manual deposit বন্ধ"))
                trx = re.sub(r"[^A-Za-z0-9]", "", f.get("trx_id", "")).upper()
                if not trx: return self.redirect("/deposit?err=" + quote("TrxID দাও"))
                if c.execute("SELECT id FROM deposits WHERE trx_id=? AND status IN ('pending','approved','paid')", (trx,)).fetchone():
                    return self.redirect("/deposit?err=" + quote("এই TrxID আগেই দেওয়া হয়েছে"))
                c.execute("INSERT INTO deposits(user_id,kind,method,amount,trx_id,created) VALUES(?,?,?,?,?,?)",
                          (u["id"], "manual", method, amount, trx, int(time.time())))
                c.commit(); c.close()
                return self.redirect("/deposit?msg=" + quote("Manual deposit পাঠানো হয়েছে, Admin approve করলে ব্যালেন্স যোগ হবে"))
            if setting(c, "auto_on") != "1": return self.redirect("/deposit?err=" + quote("Auto deposit বন্ধ"))
            key = setting(c, "quickpay_brand_key")
            if not key: return self.redirect("/deposit?err=" + quote("Auto deposit এখনো সেট হয়নি, Admin-কে বলো"))
            cur = c.execute("INSERT INTO deposits(user_id,kind,method,amount,created) VALUES(?,?,?,?,?)",
                            (u["id"], "auto", method, amount, int(time.time())))
            dep_id = cur.lastrowid; c.commit()
            payload = {"amount": amount, "method": method,
                       "metadata": {"user_id": str(u["id"]), "deposit_id": str(dep_id)}}
            if PUBLIC_URL.startswith("https://"):
                payload.update({"success_url": f"{PUBLIC_URL}/deposit/verify/{dep_id}",
                                "cancel_url": f"{PUBLIC_URL}/deposit",
                                "callback_url": f"{PUBLIC_URL}/quickpay/callback"})
            code, r = qp_call("/api/payment/create", key, payload)
            if code == 200 and r.get("pay_url"):
                c.execute("UPDATE deposits SET payment_id=? WHERE id=?", (r.get("payment_id"), dep_id)); c.commit(); c.close()
                return self.redirect(r["pay_url"])
            c.execute("UPDATE deposits SET status='failed',note=? WHERE id=?", (str(r.get("msg", ""))[:200], dep_id))
            c.commit(); c.close()
            return self.redirect("/deposit?err=" + quote(r.get("msg") or "Auto deposit এখন কাজ করছে না, পরে চেষ্টা করো"))
        # ----- admin POST -----
        if p.startswith("/admin/"):
            if not is_admin(u): return self.send_html("403", 403)
            if p == "/admin/balance":
                amt = float(f.get("amount", 0) or 0); uid = f.get("user_id")
                if f.get("act") == "add": c.execute("UPDATE users SET balance=balance+? WHERE id=?", (amt, uid))
                elif f.get("act") == "cut": c.execute("UPDATE users SET balance=MAX(0,balance-?) WHERE id=?", (amt, uid))
                else: c.execute("UPDATE users SET balance=? WHERE id=?", (max(0, amt), uid))
                c.commit(); c.close(); return self.redirect("/admin?tab=users&msg=" + quote("Balance update হয়েছে"))
            if p == "/admin/quick":
                for k in ("auto_on", "manual_on", "maintenance"):
                    set_setting(c, k, "1" if f.get(k) else "0")
                c.commit(); c.close(); return self.redirect("/admin?msg=" + quote("Save হয়েছে"))
            if p == "/admin/settings":
                for k in ("site_name", "welcome", "announcement", "max_html_kb"):
                    set_setting(c, k, f.get(k, ""))
                set_setting(c, "maintenance", "1" if f.get("maintenance") else "0")
                c.commit(); c.close(); return self.redirect("/admin?tab=settings&msg=" + quote("Save হয়েছে"))
            if p == "/admin/plan-save":
                name = re.sub(r"[<>]", "", f.get("name", "Plan"))[:60] or "Plan"
                try:
                    price = max(0.0, float(f.get("price", 0) or 0))
                    days = max(0, int(float(f.get("days", 0) or 0)))
                    slimit = max(0, int(float(f.get("site_limit", 0) or 0)))
                except Exception:
                    c.close(); return self.redirect("/admin?tab=plans&err=" + quote("Price/Days/Site limit সংখ্যায় দাও"))
                enabled = 1 if f.get("enabled") else 0
                if f.get("plan_id"):
                    c.execute("UPDATE plans SET name=?,price=?,days=?,site_limit=?,enabled=? WHERE id=?",
                              (name, price, days, slimit, enabled, f["plan_id"]))
                else:
                    c.execute("INSERT INTO plans(name,price,days,site_limit,enabled,created) VALUES(?,?,?,?,?,?)",
                              (name, price, days, slimit, enabled, int(time.time())))
                c.commit(); c.close()
                return self.redirect("/admin?tab=plans&msg=" + quote("Plan Save হয়েছে"))
            if p == "/admin/give-plan":
                pl = c.execute("SELECT * FROM plans WHERE id=?", (f.get("plan_id"),)).fetchone()
                usr = c.execute("SELECT * FROM users WHERE id=?", (f.get("user_id"),)).fetchone()
                if not pl or not usr:
                    c.close(); return self.redirect("/admin?tab=users&err=" + quote("Plan/User পাওয়া যায়নি"))
                now = int(time.time())
                base = max(now, usr["plan_until"] or 0) if plan_info(c, usr)["active"] and usr["plan_until"] else now
                until = 0 if not pl["days"] else base + int(pl["days"]) * 86400
                c.execute("UPDATE users SET plan_id=?,plan_name=?,plan_until=?,plan_sites=? WHERE id=?",
                          (pl["id"], pl["name"], until, pl["site_limit"], usr["id"]))
                c.commit(); c.close()
                return self.redirect("/admin?tab=users&msg=" + quote(f"{pl['name']} plan দেওয়া হয়েছে"))
            if p in ("/admin/deposit-settings", "/admin/check-key"):
                new_key = re.sub(r"\s+", "", f.get("brand_key", ""))
                if p == "/admin/check-key":
                    key = new_key or setting(c, "quickpay_brand_key")
                    if not key: return self.redirect("/admin?tab=auto-deposit&err=" + quote("Brand Key সেট নেই"))
                    code, r = qp_call("/api/payment/key-check", key, {})
                    ok = code == 200 and r.get("ok")
                    return self.redirect("/admin?tab=auto-deposit&" + ("msg=" if ok else "err=") +
                                         quote(r.get("msg") or ("Brand Key ঠিক আছে" if ok else "Brand Key ভুল — এটা Brand Key তো, SMS Secret না তো?")))
                if new_key:
                    code, r = qp_call("/api/payment/key-check", new_key, {})
                    if not (code == 200 and r.get("ok")):
                        c.close()
                        return self.redirect("/admin?tab=auto-deposit&err=" + quote(
                            (r.get("msg") or "Brand Key ভুল") + " — সেভ হয়নি। QuickPay Profile/API page থেকে Brand Key কপি করো, SMS Secret না।"))
                    set_setting(c, "quickpay_brand_key", new_key)
                for k in ("deposit_min", "deposit_max", "bkash_number", "nagad_number", "rocket_number"):
                    if k in f: set_setting(c, k, f.get(k, ""))
                if f.get("tab") == "manual-deposit":
                    set_setting(c, "manual_on", "1" if f.get("manual_on") else "0")
                else:
                    set_setting(c, "auto_on", "1" if f.get("auto_on") else "0")
                c.commit(); c.close()
                return self.redirect(f"/admin?tab={f.get('tab','auto-deposit')}&msg=" + quote("Save হয়েছে"))
            m = re.match(r"^/admin/(ban|del-user|toggle-site|del-site|dep-approve|dep-reject)/(.+)$", p)
            if m:
                act, ident = m.groups()
                if act == "ban": c.execute("UPDATE users SET banned=1-banned WHERE id=? AND (telegram_id IS NULL OR telegram_id!=?)", (ident, str(ADMIN_TG_ID)))
                elif act == "del-user":
                    c.execute("DELETE FROM sites WHERE user_id=?", (ident,))
                    c.execute("DELETE FROM deposits WHERE user_id=?", (ident,))
                    c.execute("DELETE FROM sessions WHERE user_id=?", (ident,))
                    c.execute("DELETE FROM users WHERE id=? AND (telegram_id IS NULL OR telegram_id!=?)", (ident, str(ADMIN_TG_ID)))
                elif act == "toggle-site": c.execute("UPDATE sites SET enabled=1-enabled WHERE id=?", (ident,))
                elif act == "del-site": c.execute("DELETE FROM sites WHERE id=?", (ident,))
                elif act == "dep-approve": credit_once(c, int(ident), "approved")
                elif act == "dep-reject":
                    c.execute("UPDATE deposits SET status='rejected' WHERE id=? AND credited=0", (ident,))
                c.commit(); c.close()
                tab = {"ban": "users", "del-user": "users", "toggle-site": "sites", "del-site": "sites", "plan-delete": "plans"}.get(act, "deposits")
                return self.redirect(f"/admin?tab={tab}&msg=" + quote("হয়ে গেছে"))
        return self.send_html("404", 404)

# ---------- Telegram mini bot (polling) ----------
def tg_api(method, payload):
    req = urllib.request.Request(f"https://api.telegram.org/bot{BOT_TOKEN}/{method}",
        data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=35) as r: return json.loads(r.read().decode())
    except Exception: return {}

def bot_loop():
    if not BOT_TOKEN: return
    if PUBLIC_URL.startswith("https://"):
        tg_api("setChatMenuButton", {"menu_button": {"type": "web_app", "text": "Open App",
                                                     "web_app": {"url": PUBLIC_URL + "/"}}})
        tg_api("setMyCommands", {"commands": [
            {"command": "start", "description": "শুরু করো"}, {"command": "app", "description": "Member Panel"},
            {"command": "create", "description": "নতুন লিংক"}, {"command": "sites", "description": "আমার সাইট"},
            {"command": "plan", "description": "Plan কিনো"},
            {"command": "deposit", "description": "ডিপোজিট"}, {"command": "balance", "description": "ব্যালেন্স"},
            {"command": "admin", "description": "Admin Panel"}]})
    offset = 0
    pages = {"/start": ("/", "Member Panel খোলো"), "/app": ("/", "Member Panel খোলো"),
             "/create": ("/create", "নতুন লিংক বানাও"), "/sites": ("/sites", "আমার সাইট"),
             "/plan": ("/plan", "Plan কিনো"),
             "/deposit": ("/deposit", "ডিপোজিট করো"), "/balance": ("/profile", "ব্যালেন্স দেখো"),
             "/admin": ("/admin", "Admin Panel খোলো")}
    while True:
        try:
            r = tg_api("getUpdates", {"offset": offset, "timeout": 25})
            for upd in r.get("result", []):
                offset = upd["update_id"] + 1
                m = upd.get("message") or {}
                chat = (m.get("chat") or {}).get("id"); text = (m.get("text") or "").strip()
                if not chat or not text.startswith("/"): continue
                cmd = text.split()[0].split("@")[0].lower()
                if cmd not in pages: cmd = "/start"
                path, label = pages[cmd]
                if cmd == "/admin" and str((m.get("from") or {}).get("id")) != str(ADMIN_TG_ID):
                    tg_api("sendMessage", {"chat_id": chat, "text": "Admin Panel শুধু Admin-এর জন্য।"}); continue
                if not PUBLIC_URL.startswith("https://"):
                    tg_api("sendMessage", {"chat_id": chat, "text": "Server-এ PUBLIC_URL সেট করা নেই, Admin-কে বলো।"}); continue
                kb = [[{"text": label, "web_app": {"url": PUBLIC_URL + path}}]]
                if cmd in ("/start", "/app"):
                    kb = [[{"text": "Member Panel", "web_app": {"url": PUBLIC_URL + "/"}},
                           {"text": "নতুন লিংক", "web_app": {"url": PUBLIC_URL + "/create"}}],
                          [{"text": "আমার সাইট", "web_app": {"url": PUBLIC_URL + "/sites"}},
                           {"text": "Plan কিনো", "web_app": {"url": PUBLIC_URL + "/plan"}}],
                          [{"text": "ডিপোজিট", "web_app": {"url": PUBLIC_URL + "/deposit"}},
                           {"text": "প্রোফাইল", "web_app": {"url": PUBLIC_URL + "/profile"}}]]
                    if str((m.get("from") or {}).get("id")) == str(ADMIN_TG_ID):
                        kb.append([{"text": "Admin Panel", "web_app": {"url": PUBLIC_URL + "/admin"}}])
                tg_api("sendMessage", {"chat_id": chat,
                    "text": "<b>HTML Hosting</b>\nPlan কিনে HTML hosting করো, নিজের লিংক নাও। কোডিং সার্ভারেই থাকবে।\nRegistration লাগবে না — বাটনে চাপ দিলেই auto login।",
                    "parse_mode": "HTML", "reply_markup": {"inline_keyboard": kb}})
        except Exception:
            time.sleep(3)

if __name__ == "__main__":
    c = db(); migrate_legacy_admin(c); c.close()
    threading.Thread(target=bot_loop, daemon=True).start()
    print(f"HTML Hosting on {PORT}, data {DATA}, bot {'on' if BOT_TOKEN else 'off'}")
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
