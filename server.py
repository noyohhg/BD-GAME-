#!/usr/bin/env python3
"""HTML Hosting + Telegram Mini Bot.
Member HTML paste/upload kore link /s/<id> pay, coding server-e thake.
Plan nai: balance deposit (manual + QuickPay auto), link toirite admin-set price kate.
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
    "announcement": "", "link_price": "10", "max_html_kb": "512",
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
    for col, typ in [("balance", "REAL DEFAULT 0"), ("telegram_id", "TEXT"), ("name", "TEXT DEFAULT ''")]:
        if col not in cols: c.execute(f"ALTER TABLE users ADD COLUMN {col} {typ}")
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
*{box-sizing:border-box;font-family:system-ui,'Segoe UI',sans-serif;-webkit-tap-highlight-color:transparent}
body{margin:0;background:linear-gradient(160deg,#070b24,#101743 55%,#2a0a3d);color:#fff;min-height:100vh}
.wrap{max-width:920px;margin:auto;padding:16px 14px 92px}
.top{display:flex;align-items:center;gap:10px;padding:6px 2px 12px}.logo{width:42px;height:42px;border-radius:13px;
background:linear-gradient(135deg,#7c3aed,#ec4899,#f59e0b);display:grid;place-items:center;font-weight:900;font-size:20px}
h1{font-size:22px;margin:0}h2{font-size:19px;margin:8px 0}h3{margin:6px 0;font-size:16px}
.sub{font-size:13px;opacity:.82}.card{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.13);
border-radius:17px;padding:15px;margin:11px 0;backdrop-filter:blur(6px)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px}
.stat{border-radius:16px;padding:14px;color:#fff}.stat b{font-size:21px;display:block}.stat span{font-size:12px;opacity:.92}
.g1{background:linear-gradient(135deg,#2563eb,#06b6d4)}.g2{background:linear-gradient(135deg,#7c3aed,#ec4899)}
.g3{background:linear-gradient(135deg,#f59e0b,#ef4444)}.g4{background:linear-gradient(135deg,#059669,#84cc16)}
input,textarea,select{width:100%;padding:11px;border-radius:11px;border:1px solid rgba(255,255,255,.22);
background:rgba(0,0,0,.28);color:#fff;margin:5px 0 10px;font-size:15px}option{color:#111}
button,.btn{display:inline-block;background:linear-gradient(90deg,#7c3aed,#ec4899);color:#fff;border:0;
padding:10px 16px;border-radius:11px;font-weight:800;cursor:pointer;text-decoration:none;font-size:14px;margin:3px 2px}
.btn2{background:linear-gradient(90deg,#2563eb,#06b6d4)}.btn3{background:linear-gradient(90deg,#059669,#22c55e)}
.btng{background:linear-gradient(90deg,#f59e0b,#f97316)}.btnr{background:linear-gradient(90deg,#dc2626,#f43f5e)}
.btns{background:rgba(255,255,255,.14)}a{color:#fde047}.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.small{font-size:12.5px;opacity:.85}.badge{display:inline-block;padding:2px 9px;border-radius:99px;font-size:12px;font-weight:700}
.on{background:#14532d;color:#86efac}.off{background:#7f1d1d;color:#fca5a5}.pend{background:#713f12;color:#fde68a}
.nav{position:fixed;left:0;right:0;bottom:0;background:rgba(8,11,36,.96);border-top:1px solid rgba(255,255,255,.15);
display:flex;justify-content:space-around;padding:7px 4px calc(7px + env(safe-area-inset-bottom));z-index:50}
.nav a{color:#cbd5e1;text-decoration:none;font-size:11px;text-align:center;padding:4px 8px;border-radius:10px}
.nav a i{display:block;font-style:normal;font-size:19px}.nav a.act{color:#fff;background:linear-gradient(135deg,#7c3aed,#ec4899)}
.notice{background:linear-gradient(90deg,#713f12,#92400e);border-radius:13px;padding:11px 14px;margin:10px 0;font-size:14px}
.err{background:linear-gradient(90deg,#7f1d1d,#991b1b);border-radius:13px;padding:11px 14px;margin:10px 0}
.ok{background:linear-gradient(90deg,#14532d,#166534);border-radius:13px;padding:11px 14px;margin:10px 0}
label{font-size:13px;font-weight:700;opacity:.92}.switch{display:flex;justify-content:space-between;align-items:center;gap:10px}
.switch input{width:auto;transform:scale(1.35)}table{width:100%;border-collapse:collapse;font-size:13.5px}
td,th{padding:7px 5px;border-bottom:1px solid rgba(255,255,255,.12);text-align:left;vertical-align:top}
.drawer{position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:80;display:none}.drawer.open{display:block}
.side{width:255px;max-width:82vw;height:100%;background:#0d1338;padding:16px;overflow:auto}
.side a{display:block;color:#e2e8f0;text-decoration:none;padding:11px 12px;border-radius:11px;margin:4px 0;font-weight:700;font-size:14px}
.side a.act{background:linear-gradient(90deg,#7c3aed,#ec4899);color:#fff}
.mono{word-break:break-all;font-size:13px}
"""

def page(c, title, body, u=None, active="home", admin=False, msg="", err=""):
    name = esc(setting(c, "site_name"))
    ann = setting(c, "announcement")
    nav_items = [("/", "⌂", "হোম", "home"), ("/sites", "▦", "আমার সাইট", "sites"),
                 ("/create", "＋", "তৈরি করো", "create"), ("/deposit", "৳", "ডিপোজিট", "deposit"),
                 ("/profile", "◉", "প্রোফাইল", "profile")]
    if u and is_admin(u): nav_items.append(("/admin", "⚙", "Admin", "admin"))
    nav = "".join(f'<a class="{"act" if active==k else ""}" href="{h}"><i>{i}</i>{t}</a>' for h, i, t, k in nav_items)
    drawer = ""
    if admin:
        tabs = [("dash", "📊 Dashboard"), ("users", "👥 Users"), ("sites", "🌐 Sites"),
                ("deposits", "💰 Deposits"), ("deposit-set", "⚡ Deposit Setting"),
                ("settings", "🛠 Site Setting"), ("bot", "🤖 Mini Bot")]
        cur = active
        drawer = ('<div class=drawer id=drawer onclick="if(event.target==this)this.classList.remove(\'open\')">'
                  '<div class=side><h3>⚙ Admin Panel</h3>' +
                  "".join(f'<a class="{"act" if cur==k else ""}" href="/admin?tab={k}">{t}</a>' for k, t in tabs) +
                  '<a href="/">← Member Panel</a></div></div>')
    return f"""<!doctype html><html lang=bn><head><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'><title>{esc(title)} | {name}</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script><style>{CSS}</style></head><body>
<div class=wrap><div class=top>{'<button class=btns onclick="document.getElementById(\'drawer\').classList.add(\'open\')">☰</button>' if admin else f'<div class=logo>{name[:1]}</div>'}
<div><h1>{name}</h1><div class=sub>{esc(setting(c,'welcome'))}</div></div></div>
{f'<div class=notice>📢 {esc(ann)}</div>' if ann else ''}
{f'<div class=ok>{esc(msg)}</div>' if msg else ''}{f'<div class=err>{esc(err)}</div>' if err else ''}
{body}</div>{drawer}<nav class=nav>{nav}</nav>
<script>
try{{var tg=window.Telegram&&Telegram.WebApp;if(tg){{tg.ready();tg.expand();
if(tg.initData&&!document.cookie.includes('tg_tried=1')){{
fetch('/api/tg-login',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{initData:tg.initData}})}})
.then(r=>r.json()).then(d=>{{document.cookie='tg_tried=1;path=/;max-age=3600';if(d.ok)location.reload();}}).catch(()=>{{}});}}}}}}catch(e){{}}
function copyTxt(t){{navigator.clipboard&&navigator.clipboard.writeText(t);alert('Copy hoyeche: '+t);}}
</script></body></html>"""

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send_html(self, html, code=200):
        b = html.encode(); self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("X-Content-Type-Options", "nosniff"); self.end_headers(); self.wfile.write(b)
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
        return self.send_html(page(c, "Login", """<div class=card><h2>Login / Register</h2>
        <p class=small>Telegram mini bot থেকে খুললে auto login হবে। ওয়েব থেকে email দিয়ে ঢোকো। Admin-এর কোনো password নেই — Admin Panel শুধু mini bot থেকে Admin Telegram ID দিয়ে খুলবে।</p>
        <form method=post action=/login><label>Email</label><input name=email required>
        <label>Password</label><input name=password type=password required>
        <button>Login</button> <button class=btn2 formaction=/register>Register</button></form></div>"""))

    # ---------- GET ----------
    def do_GET(self):
        uq = urlparse(self.path); p = uq.path; q = {k: v[0] for k, v in parse_qs(uq.query).items()}
        c = db(); u = self.user()
        msg, err = q.get("msg", ""), q.get("err", "")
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
        if p in ("/", "/sites", "/create", "/deposit", "/profile") and not u:
            if p == "/":
                price = setting(c, "link_price")
                body = f"""<div class=grid><div class="stat g2"><b>{money(price)}</b><span>প্রতি লিংক</span></div>
                <div class="stat g1"><b>Manual</b><span>ডিপোজিট</span></div>
                <div class="stat g4"><b>Auto</b><span>QuickPay ডিপোজিট</span></div></div>
                <div class=card><h2>কীভাবে কাজ করে?</h2><p>১) Login করো<br>২) ব্যালেন্সে ডিপোজিট করো<br>
                ৩) HTML paste/upload করে নিজের লিংক বানাও<br>৪) লিংক শেয়ার করো — কোডিং সার্ভারেই থাকবে</p></div>"""
                return self.send_html(page(c, "Home", body, msg=msg, err=err))
            return self.need_login(c)
        if p == "/":
            sites = c.execute("SELECT COUNT(*) n,COALESCE(SUM(views),0) v FROM sites WHERE user_id=?", (u["id"],)).fetchone()
            body = f"""<div class=grid>
            <div class="stat g2"><b>{money(u['balance'])}</b><span>ব্যালেন্স</span></div>
            <div class="stat g1"><b>{sites['n']}</b><span>আমার সাইট</span></div>
            <div class="stat g3"><b>{sites['v']}</b><span>মোট ভিউ</span></div>
            <div class="stat g4"><b>{money(setting(c,'link_price'))}</b><span>প্রতি লিংক</span></div></div>
            <div class=card><h3>⚡ তাড়াতাড়ি শুরু করো</h3><div class=row>
            <a class="btn" href=/create>＋ নতুন লিংক</a><a class="btn btn3" href=/deposit>৳ ডিপোজিট</a>
            <a class="btn btn2" href=/sites>▦ আমার সাইট</a></div></div>"""
            return self.send_html(page(c, "Home", body, u, "home", msg=msg, err=err))
        if p == "/sites":
            sites = c.execute("SELECT * FROM sites WHERE user_id=? ORDER BY created DESC", (u["id"],)).fetchall()
            items = ""
            for s in sites:
                link = (PUBLIC_URL or "") + f"/s/{s['id']}"
                items += f"""<div class=card><div class=row><b>{esc(s['name'])}</b>
                <span class="badge {'on' if s['enabled'] else 'off'}">{'ON' if s['enabled'] else 'OFF'}</span>
                <span class=small>👁 {s['views']}</span></div>
                <div class=mono><a href=/s/{s['id']} target=_blank>{esc(link)}</a></div>
                <div class=row><button class=btn2 onclick="copyTxt('{esc(link)}')">Copy Link</button>
                <a class="btn btng" href=/edit/{s['id']}>Edit</a>
                <a class="btn btns" href=/toggle/{s['id']}>{'OFF করো' if s['enabled'] else 'ON করো'}</a>
                <a class="btn btnr" href=/delete/{s['id']} onclick="return confirm('Delete hobe?')">Delete</a></div></div>"""
            return self.send_html(page(c, "My Sites", "<h2>▦ আমার সাইট</h2>" + (items or "<div class=card>এখনো সাইট নেই। <a href=/create>তৈরি করো</a></div>"), u, "sites", msg=msg, err=err))
        if p == "/create" or p.startswith("/edit/"):
            s = None
            if p.startswith("/edit/"):
                s = c.execute("SELECT * FROM sites WHERE id=? AND user_id=?", (p[6:], u["id"])).fetchone()
                if not s: return self.redirect("/sites?err=" + quote("সাইট পাওয়া যায়নি"))
            body = f"""<div class=card><h2>{'✏️ Edit' if s else '＋ নতুন লিংক'} </h2>
            {'' if s else f"<p class=small>লিংক তৈরি করতে ব্যালেন্স থেকে {money(setting(c,'link_price'))} কাটবে। তোমার ব্যালেন্স: <b>{money(u['balance'])}</b></p>"}
            <form method=post action={'/edit/'+s['id'] if s else '/create'}>
            <label>Page name</label><input name=name value="{esc(s['name']) if s else ''}" required>
            <label>HTML file upload (চাইলে)</label><input type=file accept=".html,.htm" onchange="var f=this.files[0];if(f)f.text().then(t=>document.getElementById('html').value=t)">
            <label>HTML code</label><textarea id=html name=html rows=12 required placeholder='&lt;html&gt;...'>{esc(s['html']) if s else ''}</textarea>
            <button>{'Save' if s else 'লিংক তৈরি করো'}</button></form></div>"""
            return self.send_html(page(c, "Create", body, u, "create", msg=msg, err=err))
        if p.startswith("/toggle/") or p.startswith("/delete/"):
            act, sid = p.strip("/").split("/", 1)
            if act == "toggle": c.execute("UPDATE sites SET enabled=1-enabled WHERE id=? AND user_id=?", (sid, u["id"]))
            else: c.execute("DELETE FROM sites WHERE id=? AND user_id=?", (sid, u["id"]))
            c.commit(); c.close(); return self.redirect("/sites?msg=" + quote("হয়ে গেছে"))
        if p == "/deposit":
            deps = c.execute("SELECT * FROM deposits WHERE user_id=? ORDER BY id DESC LIMIT 30", (u["id"],)).fetchall()
            nums = "".join(f"<div class=card><b>{m.title()}</b><div class=mono>{esc(setting(c,m+'_number')) or 'নম্বর সেট করা নেই'}</div>"
                           f"<button class=btn2 onclick=\"copyTxt('{esc(setting(c,m+'_number'))}')\">Copy</button></div>"
                           for m in ("bkash", "nagad", "rocket"))
            hist = ""
            for d in deps:
                badge = "on" if d["status"] in ("paid", "approved") else ("pend" if d["status"] == "pending" else "off")
                verify = f'<a class="btn btn3" href=/deposit/verify/{d["id"]}>VERIFY</a>' if d["kind"] == "auto" and d["status"] == "pending" else ""
                hist += f"""<div class=card><b>{money(d['amount'])}</b> · {esc(d['kind'])} · {esc(d['method'])}
                <span class="badge {badge}">{esc(d['status'])}</span><div class=small>#{d['id']} {esc(d['trx_id'] or '')}</div>{verify}</div>"""
            body = f"""<h2>৳ ডিপোজিট</h2><div class="stat g2"><b>{money(u['balance'])}</b><span>বর্তমান ব্যালেন্স</span></div>
            {'<div class=card><h3>⚡ Auto Deposit (QuickPay)</h3><form method=post action=/deposit/auto>'
             '<label>Amount (৳)</label><input name=amount type=number step=any required>'
             '<label>Method</label><select name=method><option value=bkash>bKash</option><option value=nagad>Nagad</option><option value=rocket>Rocket</option></select>'
             '<button>Pay Now — Payment Link বানাও</button></form></div>' if setting(c,'auto_on')=='1' else '<div class=card>Auto deposit এখন বন্ধ আছে।</div>'}
            {'<div class=card><h3>✋ Manual Deposit</h3><p class=small>নিচের নম্বরে টাকা পাঠিয়ে TrxID দাও। Admin approve করলে ব্যালেন্স যোগ হবে।</p>'+nums+
             '<form method=post action=/deposit/manual><label>Amount (৳)</label><input name=amount type=number step=any required>'
             '<label>Method</label><select name=method><option value=bkash>bKash</option><option value=nagad>Nagad</option><option value=rocket>Rocket</option></select>'
             '<label>TrxID</label><input name=trx_id required><button>Submit</button></form></div>' if setting(c,'manual_on')=='1' else '<div class=card>Manual deposit এখন বন্ধ আছে।</div>'}
            <h3>Deposit History</h3>{hist or '<div class=card>এখনো deposit নেই</div>'}"""
            return self.send_html(page(c, "Deposit", body, u, "deposit", msg=msg, err=err))
        if p.startswith("/deposit/verify/"):
            if not u: return self.need_login(c)
            return self.auto_verify(c, u, int(p.rsplit("/", 1)[1]))
        if p == "/profile":
            body = f"""<div class=card><h2>◉ প্রোফাইল</h2>
            <p><b>{esc(u['name'] or 'Member')}</b><br><span class=small>{esc(u['email'])}</span><br>
            ব্যালেন্স: <b>{money(u['balance'])}</b></p>
            <div class=row><a class="btn btn3" href=/deposit>ডিপোজিট</a>
            {'<a class="btn btng" href=/admin>Admin Panel</a>' if is_admin(u) else ''}
            <a class="btn btnr" href=/logout>Logout</a></div></div>"""
            return self.send_html(page(c, "Profile", body, u, "profile", msg=msg, err=err))
        if p == "/admin":
            if not is_admin(u):
                return self.send_html(page(c, "Admin", "<div class=card><h2>শুধু Admin ঢুকতে পারবে</h2><p class=small>Admin-এর password নেই। Mini bot থেকে /admin দিলে Admin Telegram ID মিললেই Panel খুলবে।</p></div>", u, "admin"), 403)
            return self.send_html(page(c, "Admin Panel", self.admin_body(c, q.get("tab", "dash")), u, q.get("tab", "dash"), admin=True, msg=msg, err=err))
        m = re.match(r"^/admin/(ban|del-user|toggle-site|del-site|dep-approve|dep-reject)/(.+)$", p)
        if m:
            if not is_admin(u): return self.send_html("403", 403)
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
            elif act == "dep-reject": c.execute("UPDATE deposits SET status='rejected' WHERE id=? AND credited=0", (ident,))
            c.commit(); c.close()
            tab = {"ban": "users", "del-user": "users", "toggle-site": "sites", "del-site": "sites"}.get(act, "deposits")
            return self.redirect(f"/admin?tab={tab}&msg=" + quote("হয়ে গেছে"))
        return self.send_html(page(c, "404", "<div class=card><h2>404 — পেজ নেই</h2></div>", u), 404)

    def admin_body(self, c, tab):
        if tab == "users":
            rows = ""
            for usr in c.execute("SELECT * FROM users ORDER BY id DESC").fetchall():
                n = c.execute("SELECT COUNT(*) n FROM sites WHERE user_id=?", (usr["id"],)).fetchone()["n"]
                rows += f"""<div class=card><b>{esc(usr['name'] or usr['email'])}</b> <span class=small>{esc(usr['email'])}</span>
                {'<span class="badge off">BANNED</span>' if usr['banned'] else ''}
                <div class=small>ব্যালেন্স {money(usr['balance'])} · সাইট {n} · TG {esc(usr['telegram_id'] or '-')}</div>
                <form method=post action=/admin/balance class=row><input type=hidden name=user_id value={usr['id']}>
                <input name=amount type=number step=any placeholder='৳ পরিমাণ' style="width:130px" required>
                <button name=act value=add class=btn3>যোগ</button><button name=act value=cut class=btnr>কাটো</button>
                <button name=act value=set class=btn2>Set</button></form>
                <div class=row><a class="btn btng" href=/admin/ban/{usr['id']}>{'Unban' if usr['banned'] else 'Ban'}</a>
                <a class="btn btnr" href=/admin/del-user/{usr['id']} onclick="return confirm('User + sob site delete hobe?')">Delete User</a></div></div>"""
            return "<h2>👥 Users</h2>" + rows
        if tab == "sites":
            rows = ""
            for s in c.execute("SELECT s.*,u.email FROM sites s JOIN users u ON u.id=s.user_id ORDER BY s.created DESC").fetchall():
                rows += f"""<div class=card><b>{esc(s['name'])}</b> <span class="badge {'on' if s['enabled'] else 'off'}">{'ON' if s['enabled'] else 'OFF'}</span>
                <div class=small>/s/{s['id']} · {esc(s['email'])} · 👁 {s['views']}</div>
                <div class=row><a class="btn btn2" href=/s/{s['id']} target=_blank>খোলো</a>
                <a class="btn btng" href=/admin/toggle-site/{s['id']}>ON/OFF</a>
                <a class="btn btnr" href=/admin/del-site/{s['id']} onclick="return confirm('Delete hobe?')">Delete</a></div></div>"""
            return "<h2>🌐 সব Sites</h2>" + (rows or "<div class=card>সাইট নেই</div>")
        if tab == "deposits":
            rows = ""
            for d in c.execute("SELECT d.*,u.email FROM deposits d JOIN users u ON u.id=d.user_id ORDER BY d.id DESC LIMIT 100").fetchall():
                badge = "on" if d["status"] in ("paid", "approved") else ("pend" if d["status"] == "pending" else "off")
                act = ""
                if d["status"] == "pending":
                    act = f"""<div class=row><a class="btn btn3" href=/admin/dep-approve/{d['id']}>Approve</a>
                    <a class="btn btnr" href=/admin/dep-reject/{d['id']}>Reject</a></div>"""
                rows += f"""<div class=card><b>{money(d['amount'])}</b> · {esc(d['kind'])} · {esc(d['method'])}
                <span class="badge {badge}">{esc(d['status'])}</span>
                <div class=small>#{d['id']} · {esc(d['email'])} · TrxID {esc(d['trx_id'] or '-')}</div>{act}</div>"""
            return "<h2>💰 Deposits</h2>" + (rows or "<div class=card>Deposit নেই</div>")
        if tab == "deposit-set":
            key = setting(c, "quickpay_brand_key")
            return f"""<h2>⚡ Deposit Setting</h2><div class=card>
            <form method=post action=/admin/deposit-settings>
            <div class=switch><label>Auto Deposit (QuickPay) ON</label><input type=checkbox name=auto_on {'checked' if setting(c,'auto_on')=='1' else ''}></div>
            <div class=switch><label>Manual Deposit ON</label><input type=checkbox name=manual_on {'checked' if setting(c,'manual_on')=='1' else ''}></div>
            <label>QuickPay Brand Key (SMS Secret না) — {'সেট আছে ••••'+esc(key[-4:]) if key else 'সেট নেই'}</label>
            <input name=brand_key placeholder="নতুন Brand Key বসালে যাচাই করে সেভ হবে">
            <label>Minimum deposit (৳)</label><input name=deposit_min type=number step=any value="{esc(setting(c,'deposit_min'))}">
            <label>Maximum deposit (৳)</label><input name=deposit_max type=number step=any value="{esc(setting(c,'deposit_max'))}">
            <label>bKash number (manual)</label><input name=bkash_number value="{esc(setting(c,'bkash_number'))}">
            <label>Nagad number (manual)</label><input name=nagad_number value="{esc(setting(c,'nagad_number'))}">
            <label>Rocket number (manual)</label><input name=rocket_number value="{esc(setting(c,'rocket_number'))}">
            <button>Save</button> <button class=btn2 formaction=/admin/check-key>CHECK BRAND KEY</button></form>
            <p class=small>Callback URL: <span class=mono>{esc(PUBLIC_URL)}/quickpay/callback</span></p></div>"""
        if tab == "settings":
            return f"""<h2>🛠 Site Setting</h2><div class=card><form method=post action=/admin/settings>
            <label>Site name</label><input name=site_name value="{esc(setting(c,'site_name'))}">
            <label>Welcome line</label><input name=welcome value="{esc(setting(c,'welcome'))}">
            <label>Announcement (সবার উপরে দেখাবে)</label><input name=announcement value="{esc(setting(c,'announcement'))}">
            <label>প্রতি লিংকের দাম (৳, 0 = free)</label><input name=link_price type=number step=any value="{esc(setting(c,'link_price'))}">
            <label>HTML max size (KB)</label><input name=max_html_kb type=number value="{esc(setting(c,'max_html_kb'))}">
            <div class=switch><label>Maintenance ON (member কাজ বন্ধ)</label>
            <input type=checkbox name=maintenance {'checked' if setting(c,'maintenance')=='1' else ''}></div>
            <button>Save</button></form></div>"""
        if tab == "bot":
            return f"""<h2>🤖 Mini Bot</h2><div class=card>
            <p>Bot token: <b>{'সেট আছে' if BOT_TOKEN else 'সেট নেই — Railway env BOT_TOKEN দাও'}</b><br>
            Public URL: <b>{esc(PUBLIC_URL) or 'সেট নেই — Railway env PUBLIC_URL দাও'}</b><br>
            Admin Telegram ID: <b>{esc(ADMIN_TG_ID)}</b></p>
            <p class=small>Command: /start /app /create /sites /deposit /balance /admin — প্রতিটা command নতুন page খুলবে।
            Admin Panel শুধু Admin Telegram ID থেকে খুলবে।</p></div>"""
        st = c.execute("""SELECT (SELECT COUNT(*) FROM users) users,(SELECT COUNT(*) FROM sites) sites,
            (SELECT COALESCE(SUM(views),0) FROM sites) views,(SELECT COALESCE(SUM(balance),0) FROM users) bal,
            (SELECT COUNT(*) FROM deposits WHERE status='pending') pend,
            (SELECT COALESCE(SUM(amount),0) FROM deposits WHERE credited=1) dep""").fetchone()
        return f"""<h2>📊 Dashboard</h2><div class=grid>
        <div class="stat g1"><b>{st['users']}</b><span>Users</span></div>
        <div class="stat g2"><b>{st['sites']}</b><span>Sites</span></div>
        <div class="stat g3"><b>{st['views']}</b><span>Views</span></div>
        <div class="stat g4"><b>{money(st['bal'])}</b><span>Member balance</span></div>
        <div class="stat g3"><b>{st['pend']}</b><span>Pending deposit</span></div>
        <div class="stat g1"><b>{money(st['dep'])}</b><span>মোট deposit credit</span></div></div>
        <div class=card><div class=row><a class="btn btng" href="/admin?tab=deposits">Deposit দেখো</a>
        <a class="btn btn2" href="/admin?tab=users">Users</a><a class="btn" href="/admin?tab=settings">Setting</a></div></div>"""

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
            email = f.get("email", "").strip().lower(); pw = f.get("password", "")
            if not email or len(pw) < 4: return self.redirect("/?err=" + quote("Email/password ঠিক করে দাও"))
            if p == "/register":
                if email == "admin@hosting.local" or email.endswith("@telegram.local"):
                    return self.redirect("/?err=" + quote("এই email ব্যবহার করা যাবে না"))
                try:
                    c.execute("INSERT INTO users(email,pass,created) VALUES(?,?,?)", (email, hashpw(pw), int(time.time()))); c.commit()
                except Exception: return self.redirect("/?err=" + quote("এই email আগেই আছে, Login করো"))
            r = c.execute("SELECT * FROM users WHERE email=? AND pass=?", (email, hashpw(pw))).fetchone()
            if not r: return self.redirect("/?err=" + quote("Email/password ভুল"))
            if r["banned"]: return self.redirect("/?err=" + quote("Account banned"))
            tok = secrets.token_hex(24)
            c.execute("INSERT INTO sessions VALUES(?,?,?)", (tok, r["id"], int(time.time()))); c.commit(); c.close()
            return self.redirect("/admin" if is_admin(r) else "/", f"token={tok}; Path=/; HttpOnly; SameSite=Lax")
        if not u: return self.redirect("/?err=" + quote("আগে Login করো"))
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
            price = float(setting(c, "link_price") or 0)
            if not is_admin(u) and price > 0:
                cur = c.execute("UPDATE users SET balance=balance-? WHERE id=? AND balance>=?", (price, u["id"], price))
                if not cur.rowcount:
                    c.close(); return self.redirect("/deposit?err=" + quote(f"ব্যালেন্স কম, লিংকের দাম {money(price)} — আগে ডিপোজিট করো"))
            sid = secrets.token_hex(4)
            while c.execute("SELECT id FROM sites WHERE id=?", (sid,)).fetchone(): sid = secrets.token_hex(4)
            c.execute("INSERT INTO sites(id,user_id,name,html,created) VALUES(?,?,?,?,?)", (sid, u["id"], name, html_code, int(time.time())))
            c.commit(); c.close()
            return self.redirect("/sites?msg=" + quote(f"লিংক তৈরি: /s/{sid}"))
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
            if p == "/admin/settings":
                for k in ("site_name", "welcome", "announcement", "link_price", "max_html_kb"):
                    set_setting(c, k, f.get(k, ""))
                set_setting(c, "maintenance", "1" if f.get("maintenance") else "0")
                c.commit(); c.close(); return self.redirect("/admin?tab=settings&msg=" + quote("Save হয়েছে"))
            if p in ("/admin/deposit-settings", "/admin/check-key"):
                new_key = re.sub(r"\s+", "", f.get("brand_key", ""))
                if p == "/admin/check-key":
                    key = new_key or setting(c, "quickpay_brand_key")
                    if not key: return self.redirect("/admin?tab=deposit-set&err=" + quote("Brand Key সেট নেই"))
                    code, r = qp_call("/api/payment/key-check", key, {})
                    ok = code == 200 and r.get("ok")
                    return self.redirect("/admin?tab=deposit-set&" + ("msg=" if ok else "err=") +
                                         quote(r.get("msg") or ("Brand Key ঠিক আছে" if ok else "Brand Key ভুল — এটা Brand Key তো, SMS Secret না তো?")))
                if new_key:
                    code, r = qp_call("/api/payment/key-check", new_key, {})
                    if not (code == 200 and r.get("ok")):
                        c.close()
                        return self.redirect("/admin?tab=deposit-set&err=" + quote(
                            (r.get("msg") or "Brand Key ভুল") + " — সেভ হয়নি। QuickPay Profile/API page থেকে Brand Key কপি করো, SMS Secret না।"))
                    set_setting(c, "quickpay_brand_key", new_key)
                for k in ("deposit_min", "deposit_max", "bkash_number", "nagad_number", "rocket_number"):
                    set_setting(c, k, f.get(k, ""))
                set_setting(c, "auto_on", "1" if f.get("auto_on") else "0")
                set_setting(c, "manual_on", "1" if f.get("manual_on") else "0")
                c.commit(); c.close(); return self.redirect("/admin?tab=deposit-set&msg=" + quote("Deposit setting save হয়েছে"))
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
                tab = {"ban": "users", "del-user": "users", "toggle-site": "sites", "del-site": "sites"}.get(act, "deposits")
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
            {"command": "deposit", "description": "ডিপোজিট"}, {"command": "balance", "description": "ব্যালেন্স"},
            {"command": "admin", "description": "Admin Panel"}]})
    offset = 0
    pages = {"/start": ("/", "🏠 Member Panel খোলো"), "/app": ("/", "🏠 Member Panel খোলো"),
             "/create": ("/create", "＋ নতুন লিংক বানাও"), "/sites": ("/sites", "▦ আমার সাইট"),
             "/deposit": ("/deposit", "৳ ডিপোজিট করো"), "/balance": ("/profile", "◉ ব্যালেন্স দেখো"),
             "/admin": ("/admin", "⚙ Admin Panel খোলো")}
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
                    tg_api("sendMessage", {"chat_id": chat, "text": "⛔ Admin Panel শুধু Admin-এর জন্য।"}); continue
                if not PUBLIC_URL.startswith("https://"):
                    tg_api("sendMessage", {"chat_id": chat, "text": "⚠️ Server-এ PUBLIC_URL সেট করা নেই, Admin-কে বলো।"}); continue
                tg_api("sendMessage", {"chat_id": chat,
                    "text": "🌐 <b>HTML Hosting</b>\nHTML দাও, নিজের লিংক নাও। কোডিং সার্ভারেই থাকবে।",
                    "parse_mode": "HTML",
                    "reply_markup": {"inline_keyboard": [[{"text": label, "web_app": {"url": PUBLIC_URL + path}}]]}})
        except Exception:
            time.sleep(3)

if __name__ == "__main__":
    c = db(); migrate_legacy_admin(c); c.close()
    threading.Thread(target=bot_loop, daemon=True).start()
    print(f"HTML Hosting on {PORT}, data {DATA}, bot {'on' if BOT_TOKEN else 'off'}")
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
