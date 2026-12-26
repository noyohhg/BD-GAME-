#!/usr/bin/env python3
"""HTML Hosting + Telegram Mini Bot.
Member HTML paste kore link /s/<id>, ar ZIP/sob coding file upload kore
all-coding hosting link /h/<id>/ pay, coding server-e thake. cPanel alada button/page.
White design, colourful button, side drawer, bottom Home+Menu, SVG icon, real pay logo.
Refer system, force channel join, manual deposit-e Admin bot-e message + Approve/Reject.
Full security: panel shudhu Telegram Mini Bot initData diye khule — Chrome-e
link khulle shudhu chhoto block/loader page, panel-er coding/design jay na.
Session 12 ghonta, notun Telegram login-e purono session batil. CSP/sandbox
site, CSRF, session hash+expiry, rate limit, security header.
Plan system: admin plan banay (name/price/days/site limit + cPanel ON/OFF + storage MB),
member plan kine hosting kore. cPanel plan-e thaklei khulbe, na hole lock page.
cPanel sompurno alada page/design (side menu + niche Home/Menu; Admin Panel-o alada),
file manager (upload/edit/delete/folder/ZIP), multi-file boro site /h/<id>/ link-e chole.
Deposit manual + QuickPay auto, balance diye plan kena.
Admin Panel full control. Python stdlib + SQLite.
Site link (/s/<id>) mini-bot-er moto shudhu chhoto loader dey: view-source-e
member-er coding thake na, loader server theke ekbar-baboharer token diye
encoded chunk ene page banay.
Honest limit: browser-e page cholte HTML browser-e jetei hobe, tai dokkho
keu DevTools/Network diye ber korte parbe; view-source / shohoj copy bondho.
Bot Hosting: alada page-e Python bot ZIP/file upload, BOT_TOKEN/env panel-e
(chat-e na, masked + encrypted), start/stop/restart/log. Plan-e Bot Hosting
ON thaklei khulbe, Admin plan-e set kore (bot limit shoho). Member-er Python
code server-e subprocess-e chole: alada uid, clean env (panel-er secret nai),
resource limit, plan meyad shesh/ban hole auto stop.
Honest limit: eta full VM sandbox na — code server-ei chole, dokkho member
network/file access cheshta korte parbe; alada uid + limit diye khoti komano.
Hosting notice (Admin Panel > Hosting Notice theke ON/OFF set): keu site
hosting korle Admin-er bot-e message (member ID + site link), bot hosting
korle coding ZIP + member bot-er username. BOT_TOKEN/env kokhonoi pathano
hoy na, code-e token thakleo muche dewa hoy.
Bot Hosting notun alada page-ei khule, sob bot hosting okhanei. Member
panel-e (member/cPanel/Bot Hosting page) Admin Panel-er kono link/button
nai — Admin Panel shudhu bot-e /admin command diye khule.
Bot Hosting/cPanel page-e welcome message (Welcome to cPanel/Bot Hosting,
Home/Member Panel button diye jete paren) + niche Home+Menu button thake
(Menu chap dile side menu khule; Admin > Site Setting theke welcome set kora jay).
Home-e AutoPay-er moto samne sob dorkari button (Bot Hosting, Site Hosting,
cPanel, Plan, Deposit, Gift Code, Refer) — konta dekhabe Admin set kore.
Gift Code: Admin Panel theke code banano jay (balance and/or plan, max use,
meyad), member /gift page-e code diye redeem kore, ek ID ekbar-i parbe.
Admin Panel-e sob site/cPanel/bot full control: ON/OFF, sob OFF/ON, bot
Start/Stop/Restart/Log/ZIP, site coding download, delete. Global Site
Hosting/cPanel/Bot Hosting/Gift OFF korle member-er ta bondho, Admin-er
nijer sob khola thake ebong Admin ID theke plan kinle taka kate na.
"""
import os, sqlite3, hashlib, hmac, secrets, base64, json, time, re, html as htmlmod, math, contextvars, mimetypes, io, zipfile
import threading, gzip, urllib.request, urllib.error, subprocess, signal, shutil, sys
try:
    import resource
except Exception:
    resource = None
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, quote, unquote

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
# Panel session shudhu 12 ghonta: Telegram theke beriye Chrome-e cookie diye
# beshidin panel khola jabe na, mini bot theke khulle auto refresh hobe.
SESSION_TTL = 12 * 3600

DEFAULTS = {
    "site_name": "HTML Hosting", "welcome": "সব coding hosting করো, নিজের লিংক নাও। কোডিং সার্ভারেই থাকবে।",
    "announcement": "", "max_html_kb": "512",
    "manual_on": "1", "auto_on": "1", "maintenance": "0",
    "bkash_number": "", "nagad_number": "", "rocket_number": "",
    "deposit_min": "10", "deposit_max": "200000", "quickpay_brand_key": "",
    "refer_on": "1", "refer_bonus": "10", "refer_percent": "5",
    "force_join_on": "1", "bot_username": "", "bot_hosting_on": "1",
    "notify_site_on": "1", "notify_bot_on": "1", "notify_bot_code_on": "1",
    "notify_self_on": "1", "notify_chat_id": "",
    "bot_welcome": "Welcome to Bot Hosting! এখানে তোমার সব Python Bot hosting হবে। বের হতে চান Member Panel / Home চাপ দিন।",
    "cpanel_welcome": "Welcome to cPanel! এখানে বড় সাইটের File Manager সব হবে। বের হতে চান Member Panel / Home চাপ দিন।",
    "gift_on": "1", "site_hosting_on": "1", "cpanel_on": "1",
    "home_btn_bot": "1", "home_btn_site": "1", "home_btn_cpanel": "1",
    "home_btn_plan": "1", "home_btn_deposit": "1", "home_btn_gift": "1",
    "home_btn_refer": "1", "home_btn_sites": "1",
}

_db_init_done = False
_db_init_lock = threading.Lock()
_settings_cache = None
def db():
    global _db_init_done
    c = sqlite3.connect(DB, timeout=10); c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL"); c.execute("PRAGMA synchronous=NORMAL")
    c.execute("PRAGMA busy_timeout=5000"); c.execute("PRAGMA cache_size=-8000")
    if _db_init_done:
        return c
    with _db_init_lock:
        if _db_init_done:
            return c
        _db_init(c)
        _db_init_done = True
    return c

def _db_init(c):
    c.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,pass TEXT,created INT,banned INT DEFAULT 0)")
    c.execute("CREATE TABLE IF NOT EXISTS sites(id TEXT PRIMARY KEY,user_id INT,name TEXT,html TEXT,views INT DEFAULT 0,created INT,enabled INT DEFAULT 1)")
    c.execute("CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user_id INT,created INT)")
    c.execute("CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT)")
    c.execute("""CREATE TABLE IF NOT EXISTS deposits(id INTEGER PRIMARY KEY,user_id INT,kind TEXT,method TEXT,
        amount REAL,trx_id TEXT,payment_id TEXT,status TEXT DEFAULT 'pending',credited INT DEFAULT 0,created INT,note TEXT)""")
    cols = [r[1] for r in c.execute("PRAGMA table_info(users)")]
    for col, typ in [("balance", "REAL DEFAULT 0"), ("telegram_id", "TEXT"), ("name", "TEXT DEFAULT ''"),
                     ("plan_id", "INT"), ("plan_name", "TEXT DEFAULT ''"),
                     ("plan_until", "INT DEFAULT 0"), ("plan_sites", "INT DEFAULT 0"),
                     ("ref_code", "TEXT"), ("referred_by", "INT"),
                     ("refer_earned", "REAL DEFAULT 0"),
                     ("photo_url", "TEXT DEFAULT ''"), ("username", "TEXT DEFAULT ''"),
                     ("plan_cpanel", "INT DEFAULT 0"), ("plan_storage_mb", "INT DEFAULT 0"),
                     ("plan_bot", "INT DEFAULT 0"), ("plan_bot_limit", "INT DEFAULT 0"),
                     ("theme_mode", "TEXT DEFAULT 'white'"), ("theme_color", "TEXT DEFAULT 'blue'"),
                     ("theme_effect", "TEXT DEFAULT 'none'")]:
        if col not in cols: c.execute(f"ALTER TABLE users ADD COLUMN {col} {typ}")
    c.execute("""CREATE TABLE IF NOT EXISTS channels(id INTEGER PRIMARY KEY,name TEXT,link TEXT,
        chat_id TEXT,enabled INT DEFAULT 1,created INT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS refer_earnings(id INTEGER PRIMARY KEY,referrer_id INT,
        buyer_id INT,amount REAL,kind TEXT,created INT)""")
    for r in c.execute("SELECT id FROM users WHERE ref_code IS NULL OR ref_code=''").fetchall():
        while True:
            code = secrets.token_hex(4).upper()
            if not c.execute("SELECT id FROM users WHERE ref_code=?", (code,)).fetchone(): break
        c.execute("UPDATE users SET ref_code=? WHERE id=?", (code, r[0]))
    c.commit()
    c.execute("""CREATE TABLE IF NOT EXISTS plans(id INTEGER PRIMARY KEY,name TEXT,price REAL,
        days INT,site_limit INT,enabled INT DEFAULT 1,created INT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS plan_sales(id INTEGER PRIMARY KEY,user_id INT,plan_id INT,
        plan_name TEXT,price REAL,days INT,site_limit INT,created INT)""")
    pcols = [r[1] for r in c.execute("PRAGMA table_info(plans)")]
    if "cpanel" not in pcols:
        c.execute("ALTER TABLE plans ADD COLUMN cpanel INT DEFAULT 0")
        c.execute("ALTER TABLE plans ADD COLUMN storage_mb INT DEFAULT 0")
        # Ager default plan: Pro/Premium-e cPanel chalu, Starter-e lock.
        c.execute("UPDATE plans SET cpanel=1,storage_mb=50 WHERE lower(name)='pro'")
        c.execute("UPDATE plans SET cpanel=1,storage_mb=500 WHERE lower(name)='premium'")
    if "bot" not in pcols:
        c.execute("ALTER TABLE plans ADD COLUMN bot INT DEFAULT 0")
        c.execute("ALTER TABLE plans ADD COLUMN bot_limit INT DEFAULT 0")
        # Ager default plan: Pro-te 1 bot, Premium-e 3 bot, Starter-e lock.
        c.execute("UPDATE plans SET bot=1,bot_limit=1 WHERE lower(name)='pro'")
        c.execute("UPDATE plans SET bot=1,bot_limit=3 WHERE lower(name)='premium'")
    scols = [r[1] for r in c.execute("PRAGMA table_info(plan_sales)")]
    for col in ("cpanel INT DEFAULT 0", "storage_mb INT DEFAULT 0",
                "bot INT DEFAULT 0", "bot_limit INT DEFAULT 0"):
        if col.split()[0] not in scols: c.execute(f"ALTER TABLE plan_sales ADD COLUMN {col}")
    c.execute("""CREATE TABLE IF NOT EXISTS cpanel_projects(id TEXT PRIMARY KEY,user_id INT,name TEXT,
        views INT DEFAULT 0,created INT,enabled INT DEFAULT 1)""")
    kcols = [r[1] for r in c.execute("PRAGMA table_info(cpanel_projects)")]
    if "kind" not in kcols:
        # kind='cpanel' = cPanel site, kind='hosting' = all-coding hosting (cPanel chara)
        c.execute("ALTER TABLE cpanel_projects ADD COLUMN kind TEXT DEFAULT 'cpanel'")
    c.execute("""CREATE TABLE IF NOT EXISTS cpanel_files(id INTEGER PRIMARY KEY,project_id TEXT,user_id INT,
        path TEXT,content BLOB,size INT DEFAULT 0,is_dir INT DEFAULT 0,updated INT,
        UNIQUE(project_id,path))""")
    if not c.execute("SELECT v FROM settings WHERE k='cpanel_backfill_v1'").fetchone():
        # Age kena plan-e cPanel thakle ekbar member-er account-e bosiye dey.
        c.execute("""UPDATE users SET plan_cpanel=COALESCE((SELECT cpanel FROM plans WHERE plans.id=users.plan_id),0),
                     plan_storage_mb=COALESCE((SELECT storage_mb FROM plans WHERE plans.id=users.plan_id),0)
                     WHERE plan_id IS NOT NULL""")
        c.execute("INSERT OR REPLACE INTO settings VALUES('cpanel_backfill_v1','1')"); c.commit()
    c.execute("""CREATE TABLE IF NOT EXISTS bot_projects(id TEXT PRIMARY KEY,user_id INT,name TEXT,
        entry TEXT DEFAULT '',env TEXT DEFAULT '',status TEXT DEFAULT 'stopped',
        desired INT DEFAULT 0,pid INT DEFAULT 0,restarts INT DEFAULT 0,
        last_error TEXT DEFAULT '',created INT,updated INT)""")
    bcols = [r[1] for r in c.execute("PRAGMA table_info(bot_projects)")]
    for col, typ in [("enabled", "INT DEFAULT 1"), ("bot_username", "TEXT DEFAULT ''"),
                     ("started_at", "INT DEFAULT 0")]:
        if col not in bcols: c.execute(f"ALTER TABLE bot_projects ADD COLUMN {col} {typ}")
    c.execute("""CREATE TABLE IF NOT EXISTS bot_files(id INTEGER PRIMARY KEY,project_id TEXT,user_id INT,
        path TEXT,content BLOB,size INT DEFAULT 0,updated INT,UNIQUE(project_id,path))""")
    c.execute("""CREATE TABLE IF NOT EXISTS gift_codes(id INTEGER PRIMARY KEY,code TEXT UNIQUE,
        amount REAL DEFAULT 0,plan_id INT,max_use INT DEFAULT 1,used INT DEFAULT 0,
        enabled INT DEFAULT 1,expires INT DEFAULT 0,note TEXT DEFAULT '',created INT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS gift_redemptions(id INTEGER PRIMARY KEY,gift_id INT,
        user_id INT,amount REAL DEFAULT 0,plan_name TEXT DEFAULT '',created INT,
        UNIQUE(gift_id,user_id))""")
    if not c.execute("SELECT v FROM settings WHERE k='bot_backfill_v1'").fetchone():
        c.execute("""UPDATE users SET plan_bot=COALESCE((SELECT bot FROM plans WHERE plans.id=users.plan_id),0),
                     plan_bot_limit=COALESCE((SELECT bot_limit FROM plans WHERE plans.id=users.plan_id),0)
                     WHERE plan_id IS NOT NULL""")
        c.execute("INSERT OR REPLACE INTO settings VALUES('bot_backfill_v1','1')"); c.commit()
    if not c.execute("SELECT id FROM plans LIMIT 1").fetchone() and \
       not c.execute("SELECT v FROM settings WHERE k='plans_seeded'").fetchone():
        now = int(time.time())
        for nm, pr, dy, sl, cp, st, bt, bl in [("Starter", 50, 30, 5, 0, 0, 0, 0),
                                               ("Pro", 100, 30, 20, 1, 50, 1, 1),
                                               ("Premium", 250, 90, 0, 1, 500, 1, 3)]:
            c.execute("INSERT INTO plans(name,price,days,site_limit,cpanel,storage_mb,bot,bot_limit,created) VALUES(?,?,?,?,?,?,?,?,?)",
                      (nm, pr, dy, sl, cp, st, bt, bl, now))
        c.execute("INSERT OR REPLACE INTO settings VALUES('plans_seeded','1')")
        c.commit()
    for _ix in ("CREATE INDEX IF NOT EXISTS ix_sales_created ON plan_sales(created)",
                "CREATE INDEX IF NOT EXISTS ix_dep_created ON deposits(created)",
                "CREATE INDEX IF NOT EXISTS ix_ref_created ON refer_earnings(created)",
                "CREATE INDEX IF NOT EXISTS ix_users_tg ON users(telegram_id)",
                "CREATE INDEX IF NOT EXISTS ix_sites_user ON sites(user_id)",
                "CREATE INDEX IF NOT EXISTS ix_cfiles_proj ON cpanel_files(project_id,path)",
                "CREATE INDEX IF NOT EXISTS ix_bfiles_proj ON bot_files(project_id,path)"):
        try: c.execute(_ix)
        except Exception: pass
    c.commit()
    try: os.chmod(DB, 0o600)  # member bot code jeno database porte na pare
    except Exception: pass
    return c

def hashpw(p): return hashlib.sha256(("salt:" + p).encode()).hexdigest()
def setting(c, k):
    global _settings_cache
    if _settings_cache is None:
        try: _settings_cache = {r["k"]: r["v"] for r in c.execute("SELECT k,v FROM settings")}
        except Exception: _settings_cache = {}
    return _settings_cache.get(k, DEFAULTS.get(k, ""))
def set_setting(c, k, v):
    global _settings_cache
    c.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (k, str(v)))
    if _settings_cache is not None: _settings_cache[k] = str(v)
def money(v):
    v = float(v or 0); return f"৳{v:,.2f}".replace(".00", "")
def esc(v): return htmlmod.escape(str(v if v is not None else ""), quote=True)
def is_admin(u):
    return bool(u) and bool(u["telegram_id"]) and str(u["telegram_id"]) == str(ADMIN_TG_ID)

def gen_ref_code(c):
    while True:
        code = secrets.token_hex(4).upper()
        if not c.execute("SELECT id FROM users WHERE ref_code=?", (code,)).fetchone(): return code

def gen_site_id(c):
    """Notun site-er chhoto link ID, jemon abc123 (6 okkhor).
    Purono lomba ID (jemon d3bfb91c76ab) database-e jemon ache temon-i
    thakbe, tai purono link-o ager motoi cholbe."""
    letters = "abcdefghijklmnopqrstuvwxyz"
    digits = "0123456789"
    alphabet = letters + digits
    length = 6
    while True:
        for _ in range(100):
            sid = "".join(secrets.choice(alphabet) for _ in range(length))
            # abc123-er moto ontoto ekta letter + ekta digit thakbe
            if not (any(ch in letters for ch in sid) and any(ch in digits for ch in sid)):
                continue
            if not c.execute("SELECT id FROM sites WHERE id=?", (sid,)).fetchone():
                return sid
        length += 1  # onek site hoye gele collision erate ek okkhor barbe

def ensure_tg_user(c, tg_id, name="", ref_code="", photo_url="", username=""):
    """Mini bot / tg-login theke user banay. Notun user hole refer boshe (self-refer na)."""
    tg_id = str(tg_id)
    r = c.execute("SELECT * FROM users WHERE telegram_id=?", (tg_id,)).fetchone()
    if r:
        # Protibar Telegram theke name/pic/username update (pic bodlale panel-eo bodlabe)
        photo_url = photo_url if str(photo_url or "").startswith("https://") else ""
        c.execute("""UPDATE users SET name=CASE WHEN ?!='' THEN ? ELSE name END,
                     photo_url=CASE WHEN ?!='' THEN ? ELSE photo_url END,
                     username=CASE WHEN ?!='' THEN ? ELSE username END WHERE id=?""",
                  (name, name, photo_url, photo_url, username, username, r["id"])); c.commit()
        return c.execute("SELECT * FROM users WHERE id=?", (r["id"],)).fetchone(), False
    referred_by = None
    ref_code = re.sub(r"[^A-Za-z0-9]", "", str(ref_code or "")).upper()
    if ref_code and setting(c, "refer_on") == "1":
        ref = c.execute("SELECT * FROM users WHERE ref_code=?", (ref_code,)).fetchone()
        if ref and str(ref["telegram_id"] or "") != tg_id: referred_by = ref["id"]
    photo_url = photo_url if str(photo_url or "").startswith("https://") else ""
    c.execute("""INSERT INTO users(email,pass,created,telegram_id,name,ref_code,referred_by,photo_url,username)
                 VALUES(?,?,?,?,?,?,?,?,?)""",
              (f"tg{tg_id}@telegram.local", hashpw(secrets.token_hex(16)), int(time.time()),
               tg_id, name or "Member", gen_ref_code(c), referred_by, photo_url, username or ""))
    c.commit()
    return c.execute("SELECT * FROM users WHERE telegram_id=?", (tg_id,)).fetchone(), True

# --- Colourful bot button: Telegram style primary=blue, success=green, danger=red.
# Premium custom emoji icon (icon_custom_emoji_id) shudhu bot owner Premium hole /
# Fragment username thakle kaj kore; na hole Telegram error dey — tai tg_send
# prothome colourful+premium diye pathay, fail hole style/icon khule plain
# emoji button diye abar pathay, message kokhono atke thakbe na.
PREMIUM_EMOJI = {"diamond": "5368324170671202286", "check": "5920052658743283381"}
def btn(text, style="primary", premium=None, **kw):
    b = {"text": text, "style": style}
    if premium and PREMIUM_EMOJI.get(premium): b["icon_custom_emoji_id"] = PREMIUM_EMOJI[premium]
    b.update(kw); return b

def tg_send(payload):
    r = tg_api("sendMessage", payload)
    if r.get("ok"): return r
    plain = json.loads(json.dumps(payload))
    plain["text"] = re.sub(r'<tg-emoji[^>]*>(.*?)</tg-emoji>', r'\1', plain.get("text", ""))
    for row in ((plain.get("reply_markup") or {}).get("inline_keyboard") or []):
        for b in row: b.pop("style", None); b.pop("icon_custom_emoji_id", None)
    if plain != payload: return tg_api("sendMessage", plain)
    return r

def tg_notify(chat_id, text, kb=None):
    if not BOT_TOKEN or not chat_id: return
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if kb: payload["reply_markup"] = {"inline_keyboard": kb}
    threading.Thread(target=lambda: tg_send(payload), daemon=True).start()

def _notify_chat(c):
    """Hosting notice kothay jabe: Admin set kora chat ID, na hole Admin nijei."""
    cid = str(setting(c, "notify_chat_id") or "").strip()
    return cid if re.fullmatch(r"-?\d+", cid or "") else ADMIN_TG_ID

def _member_label(u):
    try: un = ("@" + u["username"]) if u["username"] else ""
    except Exception: un = ""
    return (f"{esc(u['name'] or 'Member')}" + (f" ({esc(un)})" if un else "") +
            f"\nTelegram ID: <code>{esc(u['telegram_id'] or u['id'])}</code>")

def _notify_wanted(c, u, key):
    if setting(c, key) != "1": return False
    if is_admin(u) and setting(c, "notify_self_on") != "1": return False
    return bool(BOT_TOKEN)

def notify_site_hosting(c, u, kind, name, link, files=0, size=0):
    """Site hosting hole Admin-er bot-e soja message: member ID + site link."""
    if not _notify_wanted(c, u, "notify_site_on"): return
    kb = []
    if link.startswith("https://"):
        kb.append([btn("🌐 সাইট খোলো", "success", url=link)])
    if PUBLIC_URL.startswith("https://"):
        kb.append([btn("🛡️ Admin Panel খোলো", "primary",
                       web_app={"url": PUBLIC_URL + "/admin?tab=sites"})])
    tg_notify(_notify_chat(c),
        f"<b>🌐 নতুন Site Hosting হয়েছে</b>\nMember: {_member_label(u)}\n"
        f"ধরন: <b>{esc(kind)}</b>\nসাইটের নাম: <b>{esc(name)}</b>\n"
        + (f"ফাইল: {files}টা · {esc(fmt_bytes(size))}\n" if files else "")
        + f"লিংক: {esc(link)}", kb or None)

def _member_bot_username(token):
    """Member-er bot token diye getMe: bot-er username (token pathano hoy na)."""
    if not token or not valid_bot_token(token): return ""
    try:
        req = urllib.request.Request(f"https://api.telegram.org/bot{token}/getMe", method="GET")
        with urllib.request.urlopen(req, timeout=8) as r:
            me = json.loads(r.read().decode())
        return str((me.get("result") or {}).get("username") or "") if me.get("ok") else ""
    except Exception:
        return ""

def tg_send_document(chat_id, filename, data, caption=""):
    """Admin bot-e coding ZIP file pathano (multipart sendDocument)."""
    if not BOT_TOKEN or not chat_id: return {}
    boundary = "----hatch" + secrets.token_hex(12)
    parts = []
    def field(nm, val):
        parts.append((f"--{boundary}\r\nContent-Disposition: form-data; name=\"{nm}\"\r\n\r\n{val}\r\n").encode())
    field("chat_id", str(chat_id))
    if caption:
        field("caption", caption[:1000]); field("parse_mode", "HTML")
    parts.append((f"--{boundary}\r\nContent-Disposition: form-data; name=\"document\"; "
                  f"filename=\"{filename}\"\r\nContent-Type: application/zip\r\n\r\n").encode())
    parts.append(data); parts.append(f"\r\n--{boundary}--\r\n".encode())
    req = urllib.request.Request(f"https://api.telegram.org/bot{BOT_TOKEN}/sendDocument",
        data=b"".join(parts),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return json.loads(r.read().decode())
    except Exception:
        return {}

def notify_bot_hosting(c, u, name, pid, entry, items, token):
    """Bot hosting hole Admin-er bot-e message: member ID, bot username,
    ar coding ZIP (BOT_TOKEN/env kokhonoi na, code-e token thakleo muchhe)."""
    if not _notify_wanted(c, u, "notify_bot_on"): return
    chat = _notify_chat(c); send_code = setting(c, "notify_bot_code_on") == "1"
    label = _member_label(u); total = sum(len(v) for v in items.values())
    def work():
        uname = _member_bot_username(token)
        kb = []
        if uname:
            kb.append([btn(f"🤖 @{uname} খোলো", "success", url=f"https://t.me/{uname}")])
        if PUBLIC_URL.startswith("https://"):
            kb.append([btn("🛡️ Admin Panel খোলো", "primary",
                           web_app={"url": PUBLIC_URL + "/admin?tab=bots"})])
        tg_send({"chat_id": chat, "parse_mode": "HTML",
                 "text": (f"<b>🤖 নতুন Bot Hosting হয়েছে</b>\nMember: {label}\n"
                          f"Bot-এর নাম: <b>{esc(name)}</b>\n"
                          f"Bot username: <b>{('@' + esc(uname)) if uname else 'পাওয়া যায়নি (token নেই/ভুল)'}</b>\n"
                          f"Main file: <code>{esc(entry or 'main.py')}</code> · ফাইল: {len(items)}টা · {esc(fmt_bytes(total))}\n"
                          f"Bot ID: <code>{esc(pid)}</code>"
                          + ("\nCoding ZIP নিচে পাঠানো হয়েছে (BOT_TOKEN/env ছাড়া)।" if send_code else "")),
                 **({"reply_markup": {"inline_keyboard": kb}} if kb else {})})
        if send_code:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for fp, data in sorted(items.items()):
                    if token and token.encode() in data:
                        data = data.replace(token.encode(), b"[BOT_TOKEN hidden]")
                    z.writestr(fp, data)
            safe = re.sub(r"[^A-Za-z0-9._-]+", "-", str(name))[:40].strip("-") or "bot"
            tg_send_document(chat, f"{safe}-coding.zip", buf.getvalue(),
                             f"🤖 <b>{esc(name)}</b> — coding (BOT_TOKEN/env ছাড়া)")
    threading.Thread(target=work, daemon=True).start()

def refer_reward(c, buyer, price):
    """Plan kinle referrer bonus pay: prothom plan-e fixed bonus + proti plan-e % commission.
    Buyer transaction-er bhitore call hoy. (referrer_tg, mot_amount) ferot dey."""
    if setting(c, "refer_on") != "1" or not buyer["referred_by"]: return None, 0
    ref = c.execute("SELECT * FROM users WHERE id=?", (buyer["referred_by"],)).fetchone()
    if not ref or ref["banned"]: return None, 0
    first = c.execute("SELECT COUNT(*) n FROM plan_sales WHERE user_id=?", (buyer["id"],)).fetchone()["n"] == 1
    total = 0
    if first:
        bonus = max(0.0, float(setting(c, "refer_bonus") or 0))
        if bonus:
            c.execute("INSERT INTO refer_earnings(referrer_id,buyer_id,amount,kind,created) VALUES(?,?,?,?,?)",
                      (ref["id"], buyer["id"], bonus, "bonus", int(time.time()))); total += bonus
    pct = max(0.0, min(100.0, float(setting(c, "refer_percent") or 0)))
    comm = round(float(price or 0) * pct / 100.0, 2)
    if comm:
        c.execute("INSERT INTO refer_earnings(referrer_id,buyer_id,amount,kind,created) VALUES(?,?,?,?,?)",
                  (ref["id"], buyer["id"], comm, "commission", int(time.time()))); total += comm
    if total:
        c.execute("UPDATE users SET balance=balance+?,refer_earned=refer_earned+? WHERE id=?",
                  (total, total, ref["id"]))
    return ref["telegram_id"], total

_join_cache = {}
def force_join_missing(c, u, fresh=False):
    """Join na kora channel list. Bot channel-er admin hote hobe, nahole check hobe na
    ebong channel-ta missing dekhabe (Admin test button-e karon dekhbe)."""
    if not u or is_admin(u) or setting(c, "force_join_on") != "1" or not BOT_TOKEN: return []
    chans = c.execute("SELECT * FROM channels WHERE enabled=1 ORDER BY id").fetchall()
    if not chans: return []
    key = str(u["telegram_id"] or u["id"]); now = time.time()
    hit = _join_cache.get(key)
    if hit and not fresh and now - hit[0] < 60: return hit[1]
    missing = []
    for ch in chans:
        r = tg_api("getChatMember", {"chat_id": ch["chat_id"], "user_id": int(u["telegram_id"])})
        st = ((r.get("result") or {}).get("status") or "") if r.get("ok") else ""
        joined = st in ("member", "administrator", "creator") or \
                 (st == "restricted" and (r.get("result") or {}).get("is_member"))
        if not joined: missing.append(ch)
    _join_cache[key] = (now, missing)
    return missing

_csrf_ctx = contextvars.ContextVar("csrf", default="")
def csrf_token():
    tok = _csrf_ctx.get()
    return hmac.new(b"csrf", tok.encode(), hashlib.sha256).hexdigest()[:32] if tok else ""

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
 "gift": '<rect x="3.5" y="8" width="17" height="4"/><path d="M5.5 12v9h13v-9M12 8v13"/><path d="M12 8c-4 0-5-1.6-5-3.2C7 3 9.5 2.6 11 4.4L12 8zM12 8c4 0 5-1.6 5-3.2C17 3 14.5 2.6 13 4.4L12 8z"/>',
 "share": '<circle cx="6" cy="12" r="2.6"/><circle cx="17.5" cy="5.5" r="2.6"/><circle cx="17.5" cy="18.5" r="2.6"/><path d="M8.4 10.8 15.2 6.7M8.4 13.2l6.8 4.1"/>',
 "send": '<path d="M21 3 10.5 13.5M21 3l-6.8 18-3.7-7.5L3 9.8z"/>',
 "megaphone": '<path d="M3 11v3l4 .8V10.2z"/><path d="M7 10.2 19 5v14l-12-4.2"/><path d="M9 15.4V19a2 2 0 0 0 4 0v-2.6"/>',
 "sales": '<path d="M6 3h12v18l-2-1.5L14 21l-2-1.5L10 21l-2-1.5L6 21z"/><path d="M9 8h6M9 12h6"/>',
 "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
 "file": '<path d="M6 2h8l5 5v15H6z"/><path d="M14 2v5h5"/>',
 "lock": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/><circle cx="12" cy="15.5" r="1.3" fill="currentColor"/>',
 "server": '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 7.5h.01M7 16.5h.01"/>',
 "download": '<path d="M12 4v12M6.5 11.5 12 17l5.5-5.5"/><path d="M4 21h16"/>',
 "archive": '<rect x="3" y="4" width="18" height="5" rx="1"/><path d="M5 9v11h14V9M10 13h4"/>',
 "back": '<path d="M15 5l-7 7 7 7"/>',
 "refresh": '<path d="M20 12a8 8 0 1 1-2.3-5.6M20 4v5h-5"/>',
}
def icon(name, size=20):
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="currentColor" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-4px">'
            f'{ICONS.get(name, ICONS["home"])}</svg>')

def plan_info(c, u):
    """Member-er current plan. active hole hosting cholbe."""
    if not u or not u["plan_id"]:
        return {"active": False, "name": "", "until": 0, "sites": 0, "days_left": 0, "lifetime": False,
                "cpanel": False, "storage_mb": 0, "bot": False, "bot_limit": 0}
    until = u["plan_until"] or 0
    lifetime = until == 0
    active = lifetime or until > int(time.time())
    days_left = 0 if lifetime else max(0, (until - int(time.time()) + 86399) // 86400)
    try: cp = bool(u["plan_cpanel"]); st = int(u["plan_storage_mb"] or 0)
    except Exception: cp, st = False, 0
    try: bt = bool(u["plan_bot"]); bl = int(u["plan_bot_limit"] or 0)
    except Exception: bt, bl = False, 0
    return {"active": active, "name": u["plan_name"] or "Plan", "until": until,
            "sites": u["plan_sites"] or 0, "days_left": days_left, "lifetime": lifetime,
            "cpanel": cp and active, "storage_mb": st,
            "bot": bt and active, "bot_limit": bl}

def gen_gift_code(c):
    while True:
        code = "GIFT-" + "-".join(secrets.token_hex(2).upper() for _ in range(3))
        if not c.execute("SELECT id FROM gift_codes WHERE code=?", (code,)).fetchone():
            return code

def apply_plan(c, usr, pl):
    """Plan bosay (meyad thakle din jog). Return (until,). Taka kata ekhane hoy na."""
    now = int(time.time())
    base = max(now, usr["plan_until"] or 0) if plan_info(c, usr)["active"] and usr["plan_until"] else now
    until = 0 if not pl["days"] else base + int(pl["days"]) * 86400
    c.execute("""UPDATE users SET plan_id=?,plan_name=?,plan_until=?,plan_sites=?,
                 plan_cpanel=?,plan_storage_mb=?,plan_bot=?,plan_bot_limit=? WHERE id=?""",
              (pl["id"], pl["name"], until, pl["site_limit"],
               int(pl["cpanel"] or 0), int(pl["storage_mb"] or 0),
               int(pl["bot"] or 0), int(pl["bot_limit"] or 0), usr["id"]))
    return until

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
body{margin:0;background:#f4f7ff;color:#12244d;min-height:100vh}
.wrap{max-width:560px;margin:auto;padding:14px 14px 96px}
.top{display:flex;align-items:center;gap:11px;background:#fff;border:1px solid #e3ebff;border-radius:22px;padding:13px 15px;margin-bottom:13px;box-shadow:0 4px 18px rgba(20,50,120,.07)}
.avatar{width:52px;height:52px;overflow:hidden;position:relative}.avatar img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}.welc{font-size:13px;color:#155eef;font-weight:600;line-height:1.3}.avatar{width:52px;height:52px;border-radius:15px;background:linear-gradient(135deg,#e2136e,#f5a623);color:#fff;display:grid;place-items:center;font-weight:700;font-size:21px;flex:none;box-shadow:0 6px 14px rgba(226,19,110,.3)}
.logo{width:48px;height:48px;border-radius:15px;background:linear-gradient(135deg,#155eef,#7c3aed);color:#fff;display:grid;place-items:center;flex:none;box-shadow:0 6px 14px rgba(21,94,239,.3)}
h1{font-size:18px;margin:0;line-height:1.25}h2{font-size:18px;margin:8px 0}h3{margin:6px 0;font-size:16px}
.sub{font-size:12.5px;color:#68779c}
.balpill{margin-left:auto;background:#fff3cf;border:1px solid #ffd23e;color:#9a6a00;border-radius:99px;padding:7px 14px;font-weight:700;font-size:14.5px;white-space:nowrap}
.card{background:#fff;border:1px solid #e3ebff;border-radius:22px;padding:17px;margin:12px 0;box-shadow:0 4px 18px rgba(20,50,120,.07)}
.hero{background:linear-gradient(120deg,#155eef,#7c3aed 65%,#e2136e);border-radius:24px;padding:20px;margin:12px 0;position:relative;overflow:hidden;box-shadow:0 10px 26px rgba(21,94,239,.35)}
.hero:after{content:'';position:absolute;right:-46px;top:-46px;width:170px;height:170px;border-radius:50%;background:rgba(255,210,62,.25)}
.hero .lab{font-size:14px;color:#ffe27a;font-weight:600}.hero .amt{font-size:38px;font-weight:700;line-height:1.15;margin:2px 0 13px;color:#fff}
.hero .row{position:relative;z-index:1}
.wbtn{background:linear-gradient(90deg,#ffd23e,#f5a623);color:#5c3d00!important;padding:10px 20px;border-radius:13px;font-weight:700;text-decoration:none;font-size:15px;display:inline-flex;gap:7px;align-items:center;box-shadow:0 6px 16px rgba(245,166,35,.45)}
.gbtn{background:rgba(255,255,255,.18);border:1.5px solid rgba(255,255,255,.7);color:#fff!important;padding:10px 20px;border-radius:13px;font-weight:700;text-decoration:none;font-size:15px;display:inline-flex;gap:7px;align-items:center}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:12px 0}
.grid2{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin:12px 0}
.stat{background:#fff;border:1px solid #e3ebff;border-radius:19px;padding:14px 13px;box-shadow:0 4px 16px rgba(20,50,120,.06)}
.stat .ic{width:38px;height:38px;border-radius:12px;display:grid;place-items:center;margin-bottom:9px;color:#fff}
.stat b{font-size:19px;display:block;line-height:1.2}.stat span{font-size:12px;color:#68779c}
.i1{background:linear-gradient(135deg,#ffd23e,#f5a623);color:#5c3d00!important}.i2{background:linear-gradient(135deg,#38b6ff,#155eef)}
.i3{background:linear-gradient(135deg,#00c853,#047857)}.i4{background:linear-gradient(135deg,#fb923c,#ea580c)}
.i5{background:linear-gradient(135deg,#f43f8e,#c2185b)}.i6{background:linear-gradient(135deg,#7c3aed,#155eef)}
input,textarea,select{width:100%;padding:13px 15px;border-radius:14px;border:1.5px solid #d7e2f7;background:#fbfcff;color:#12244d;margin:6px 0 12px;font-size:15px}option{color:#111}
input:focus,textarea:focus,select:focus{outline:2px solid #155eef;border-color:transparent;background:#fff}
button,.btn{display:inline-flex;gap:7px;align-items:center;justify-content:center;background:linear-gradient(90deg,#155eef,#7c3aed);color:#fff;border:0;padding:11px 18px;border-radius:13px;font-weight:700;cursor:pointer;text-decoration:none;font-size:14.5px;margin:3px 2px;box-shadow:0 6px 16px rgba(21,94,239,.3);transition:transform .08s}
button:active,.btn:active{transform:scale(.96)}
.bigbtn{width:100%;padding:15px;font-size:16.5px;border-radius:15px;text-align:center}
.btn2{background:linear-gradient(90deg,#38b6ff,#155eef);box-shadow:0 6px 16px rgba(56,182,255,.35)}
.btn3{background:linear-gradient(90deg,#00c853,#047857);box-shadow:0 6px 16px rgba(0,200,83,.32)}
.btng{background:linear-gradient(90deg,#fb923c,#ea580c);box-shadow:0 6px 16px rgba(251,146,60,.35)}
.btnr{background:linear-gradient(90deg,#ef4444,#e11d48);box-shadow:0 6px 16px rgba(239,68,68,.32)}
.btnp{background:linear-gradient(90deg,#f43f8e,#c2185b);box-shadow:0 6px 16px rgba(244,63,142,.32)}
.btns{background:#eef3ff;color:#12244d;border:1.5px solid #d7e2f7;box-shadow:none}
a{color:#155eef}.row{display:flex;gap:9px;flex-wrap:wrap;align-items:center}
.small{font-size:12.5px;color:#68779c}.badge{display:inline-block;padding:2px 10px;border-radius:99px;font-size:12px;font-weight:700}
.on{background:#dcfce7;color:#047857}.off{background:#ffe4e6;color:#be123c}.pend{background:#fef3c7;color:#b45309}
.nav{position:fixed;left:50%;transform:translateX(-50%);width:min(560px,100%);bottom:0;background:rgba(255,255,255,.97);border-top:1px solid #e3ebff;display:flex;justify-content:space-around;padding:8px 6px calc(8px + env(safe-area-inset-bottom));z-index:50;box-shadow:0 -4px 20px rgba(20,50,120,.08)}
.nav a{color:#68779c;text-decoration:none;font-size:12px;text-align:center;padding:6px 34px;border-radius:14px;font-weight:700}
.nav a svg{display:block;margin:0 auto 2px}
.nav a.act{color:#fff;background:linear-gradient(120deg,#155eef,#7c3aed);box-shadow:0 6px 16px rgba(21,94,239,.35)}
.notice{background:#fffbeb;border:1px solid #fcd34d;color:#92400e;border-radius:15px;padding:11px 14px;margin:10px 0;font-size:14px}
.err{background:#fff1f2;border:1px solid #fda4af;color:#9f1239;border-radius:15px;padding:11px 14px;margin:10px 0}
.ok{background:#ecfdf5;border:1px solid #6ee7b7;color:#065f46;border-radius:15px;padding:11px 14px;margin:10px 0}
label{font-size:13.5px;font-weight:600;color:#33456e}.switch{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:7px 0}
.switch input{width:auto;transform:scale(1.4);accent-color:#155eef}
.drawer{position:fixed;inset:0;background:rgba(10,25,70,.5);z-index:80;display:none}.drawer.open{display:block}
.side{width:272px;max-width:86vw;height:100%;background:#fff;border-right:1px solid #e3ebff;padding:17px;overflow:auto}
.side .sbrand{display:flex;align-items:center;gap:10px;padding-bottom:14px;border-bottom:1px solid #e3ebff;margin-bottom:10px}
.side a{display:flex;align-items:center;gap:11px;color:#12244d;text-decoration:none;padding:11px 12px;border-radius:13px;margin:5px 0;font-weight:600;font-size:14.5px}
.side a i{width:34px;height:34px;border-radius:11px;display:grid;place-items:center;font-style:normal;color:#fff;flex:none}
.side a.act{background:#e8f0ff;color:#0b3fa8;border:1px solid #c7dbff}
.mono{word-break:break-all;font-size:13px}
.upload{border:1.5px dashed #38b6ff;background:#eff6ff;border-radius:16px;padding:20px;text-align:center;margin:6px 0 12px;cursor:pointer}
.upload b{display:block;font-size:15.5px}.upload span{font-size:12.5px;color:#68779c}
.seg{display:flex;background:#eef3ff;border:1px solid #d7e2f7;border-radius:15px;padding:5px;margin:6px 0 12px}
.seg button{flex:1;margin:0;background:transparent;color:#68779c;border-radius:11px;box-shadow:none}
.seg button.act{background:linear-gradient(90deg,#155eef,#7c3aed);color:#fff;box-shadow:0 5px 14px rgba(21,94,239,.3)}
.paycard{border-radius:17px;padding:14px 16px;margin:9px 0;color:#fff;display:flex;align-items:center;gap:13px;box-shadow:0 8px 20px rgba(20,50,120,.18)}
.pay-bkash{background:linear-gradient(120deg,#e2136e,#a30d4f)}.pay-nagad{background:linear-gradient(120deg,#f6921e,#d97706)}
.pay-rocket{background:linear-gradient(120deg,#7c3aed,#5b21b6)}
.paycard .mono{font-size:16px;font-weight:700}
.paylogo{width:52px;height:52px;object-fit:contain;background:#fff;border-radius:13px;padding:4px;flex:none}
.paylogo-sm{width:40px;height:40px;object-fit:contain;background:#fff;border-radius:10px;padding:3px;flex:none}
.sec{display:flex;align-items:center;gap:10px;margin:4px 0 8px}.sec .ic{width:36px;height:36px;border-radius:11px;display:grid;place-items:center;color:#fff}
.plancard{background:#fff;border:1.5px solid #d7e2f7;border-radius:22px;padding:18px;margin:12px 0;position:relative;overflow:hidden;box-shadow:0 4px 18px rgba(20,50,120,.07)}
.plancard.hot{border:2px solid #f5a623;box-shadow:0 10px 26px rgba(245,166,35,.25)}
.plancard .pname{font-size:15px;font-weight:700;color:#7c3aed;display:flex;gap:8px;align-items:center}
.plancard .pprice{font-size:34px;font-weight:700;color:#12244d;line-height:1.2}
.plancard .pprice span{font-size:14px;color:#68779c;font-weight:600}
.pfeat{display:flex;gap:8px;align-items:center;font-size:14px;margin:6px 0;color:#33456e}.pfeat svg{color:#00a86b;flex:none}
.progress{height:9px;background:#e6edfb;border-radius:99px;overflow:hidden;margin:8px 0}
.progress i{display:block;height:100%;background:linear-gradient(90deg,#ffd23e,#f5a623);border-radius:99px}
.shortcuts{display:grid;grid-template-columns:repeat(4,1fr);gap:9px;margin:12px 0}
.shortcuts a{background:#fff;border:1px solid #e3ebff;border-radius:17px;padding:13px 5px;text-align:center;text-decoration:none;color:#12244d;font-weight:700;font-size:12px;box-shadow:0 4px 16px rgba(20,50,120,.06);line-height:1.3}
.shortcuts i{width:40px;height:40px;border-radius:13px;display:grid;place-items:center;margin:0 auto 7px;font-style:normal;color:#fff}
.shortcuts small{display:block;color:#be123c;font-size:10.5px;font-weight:700}
.welcomecard{background:linear-gradient(120deg,#fff7ed,#fdf2f8);border:1.5px solid #fcd34d;border-radius:20px;padding:15px 17px;margin:12px 0;box-shadow:0 4px 18px rgba(245,166,35,.16)}
.welcomecard b{font-size:16px}.welcomecard p{margin:5px 0 0;color:#5b6b8c;font-size:13.5px;line-height:1.55}
@media(max-width:430px){.shortcuts{grid-template-columns:repeat(4,1fr);gap:7px}.shortcuts a{font-size:11px;padding:11px 2px}}
.refcode{border:1.5px dashed #7c3aed;background:#f5f0ff;color:#5b21b6;border-radius:15px;padding:14px;margin:8px 0;text-align:center;font-size:17px;font-weight:700;word-break:break-all}
.joinrow{display:flex;align-items:center;gap:12px;background:#fff;border:1.5px solid #d7e2f7;border-radius:17px;padding:14px;margin:10px 0;box-shadow:0 4px 16px rgba(20,50,120,.06)}
.joinrow .ic{width:42px;height:42px;border-radius:13px;display:grid;place-items:center;color:#fff;flex:none}
form.inline{display:inline}
"""

_avatar_cache = {}
def avatar_src(u):
    """ID logo: Telegram photo_url, na thakle bot diye ana /avatar/<id> proxy."""
    try: photo = u["photo_url"] if u else ""
    except Exception: photo = ""
    if photo and str(photo).startswith("https://"): return photo
    try: tg = str(u["telegram_id"] or "") if u else ""
    except Exception: tg = ""
    return f"/avatar/{tg}" if tg.isdigit() else ""
def avatar_html(u, size=None):
    """Telegram profile pic (ID logo) dekhabe, na parle name-er prothom okkhor."""
    style = f' style="width:{size}px;height:{size}px;font-size:{int(size*0.42)}px"' if size else ""
    letter = esc(((u["name"] if u else "") or "M")[:1].upper())
    src = avatar_src(u)
    img = f'<img src="{esc(src)}" alt="" referrerpolicy=no-referrer onerror="this.remove()">' if src else ""
    return f'<div class=avatar{style}>{letter}{img}</div>'


THEME_COLORS = {
 "blue": ("নীল", "#155eef", "#7c3aed"), "purple": ("বেগুনি", "#7c3aed", "#e2136e"),
 "pink": ("গোলাপি", "#f43f8e", "#c2185b"), "green": ("সবুজ", "#00a86b", "#047857"),
 "orange": ("কমলা", "#fb923c", "#ea580c"), "red": ("লাল", "#ef4444", "#e11d48"),
 "gold": ("সোনালি", "#f5a623", "#b45309"), "teal": ("টিল", "#14b8a6", "#0f766e"),
}
THEME_EFFECTS = {"none":"কোনো effect নেই","glow":"Glow","glass":"Glass","neon":"Neon","rainbow":"Rainbow"}
def theme_css(u):
    if not u: return ""
    try:
        mode = u["theme_mode"] or "white"; color = u["theme_color"] or "blue"; effect = u["theme_effect"] or "none"
    except Exception:
        mode, color, effect = "white", "blue", "none"
    if color not in THEME_COLORS: color = "blue"
    _, a, b = THEME_COLORS[color]
    css = f"""
button:not(.btn2):not(.btn3):not(.btng):not(.btnr):not(.btnp):not(.btns),.btn:not(.btn2):not(.btn3):not(.btng):not(.btnr):not(.btnp):not(.btns),.seg button.act,.nav a.act{{background:linear-gradient(90deg,{a},{b})!important}}
.hero{{background:linear-gradient(120deg,{a},{b})!important}}
.welc,a,.plancard .pname{{color:{a}}}
.side a.act,.aside a.act{{border-color:{a}66!important}}
input:focus,textarea:focus,select:focus{{outline-color:{a}!important}}
.switch input{{accent-color:{a}}}
"""
    if mode == "black":
        css += f"""
body{{background:#070b18!important;color:#eef3ff!important}}
.card,.top,.stat,.plancard,.shortcuts a,.side,.aside,.joinrow,.welcomecard{{background:#121a30!important;color:#eef3ff!important;border-color:#26365e!important}}
.nav{{background:rgba(10,15,32,.97)!important;border-color:#26365e!important}}
.atop{{background:rgba(7,11,24,.94)!important}}
.small,.sub,.stat span,.plancard .pprice span,.pfeat,label{{color:#9fb0d0!important}}
.plancard .pprice,h1,h2,h3,b{{color:#eef3ff}}
input,textarea,select{{background:#0b1226!important;color:#eef3ff!important;border-color:#2b3d68!important}}
.btns{{background:#1b2747!important;color:#eef3ff!important;border-color:#2b3d68!important}}
.side a,.aside a,.shortcuts a,.nav a{{color:#dbe7ff!important}}
.side a.act,.aside a.act{{background:#1b2747!important;color:#fff!important}}
.seg{{background:#0b1226!important;border-color:#2b3d68!important}}
.upload{{background:#0b1226!important}}
.refcode{{background:#171233!important;color:#d8ccff!important}}
"""
    if effect == "glow":
        css += f".card,.top,.stat,.plancard{{box-shadow:0 8px 30px {a}45!important}}button,.btn{{box-shadow:0 8px 24px {a}66!important}}"
    elif effect == "glass":
        css += ".card,.top,.stat,.plancard,.shortcuts a{backdrop-filter:blur(14px);background:rgba(255,255,255,.72)!important}" + (".card,.top,.stat,.plancard,.shortcuts a{background:rgba(18,26,48,.72)!important}" if mode=="black" else "")
    elif effect == "neon":
        css += f".card,.top,.plancard{{border:1.5px solid {a}!important;box-shadow:0 0 18px {a}88,inset 0 0 12px {a}33!important}}"
    elif effect == "rainbow":
        css += """
@keyframes themeRainbow{0%{background-position:0% 50%}50%{background-position:100% 50%}100%{background-position:0% 50%}}
.hero,button.bigbtn,.btn.bigbtn{background:linear-gradient(90deg,#155eef,#7c3aed,#e2136e,#f5a623,#00a86b,#155eef)!important;background-size:300% 300%!important;animation:themeRainbow 6s ease infinite}
"""
    return css
def fmt_uptime(sec):
    sec=max(0,int(sec or 0)); d,sec=divmod(sec,86400); h,sec=divmod(sec,3600); m,sec=divmod(sec,60)
    return (f"{d} দিন " if d else "")+(f"{h} ঘণ্টা " if h else "")+f"{m} মিনিট {sec} সেকেন্ড"

def page(c, title, body, u=None, active="home", admin=False, msg="", err=""):
    name = esc(setting(c, "site_name"))
    ann = setting(c, "announcement")
    menu_items = [("/", "home", "i6", "হোম", "home"), ("/sites", "globe", "i2", "আমার সাইট", "sites"),
                  ("/site-hosting", "globe", "i1", "Site Hosting — All Coding", "create"),
                  ("/html-hosting", "file", "i2", "HTML Hosting — এক পেজ", "html"),
                  ("/cpanel", "server", "i3", "cPanel — বড় সাইট", "cpanel"),
                  ("/bot", "bot", "i5", "Bot Hosting — Python Bot", "bot"),
                  ("/plan", "crown", "i1", "Plan", "plan"),
                  ("/gift", "gift", "i5", "Gift Code", "gift"),
                  ("/refer", "gift", "i1", "Refer / আয় করো", "refer"),
                  ("/deposit/auto-pay", "bolt", "i3", "Auto Pay", "deposit"),
                  ("/deposit/manual-pay", "card", "i4", "Manually Pay", "manual"),
                  ("/appearance", "sliders", "i5", "Colour / Effect", "appearance"),
                  ("/profile", "user", "i6", "প্রোফাইল", "profile")]
    drawer_links = "".join(
        f'<a class="{"act" if active==k else ""}" href="{h}"><i class={cls}>{icon(i,18)}</i>{t}</a>'
        for h, i, cls, t, k in menu_items)
    drawer_brand = (f'<div class=sbrand>{avatar_html(u)}<div><h1>{esc(u["name"] or "Member")}</h1>'
                    f'<div class=welc>{esc(setting(c,"welcome"))}</div>'
                    f'<div class=sub>{name} · ID: {esc(u["telegram_id"] or u["id"])}</div></div></div>') if u else \
                   (f'<div class=sbrand><div class=logo>{icon("globe",24)}</div>'
                    f'<div><h1>{name}</h1><div class=sub>{esc(setting(c,"welcome"))}</div></div></div>')
    drawer = f"""<div class=drawer id=drawer onclick="if(event.target==this)this.classList.remove('open')">
    <div class=side>{drawer_brand}{drawer_links}</div></div>"""
    act_home = "act" if active == "home" else ""
    nav = (f'<a class="{act_home}" href="/">{icon("home",22)}Home</a>'
           f'<a href="#" id="menuBtn">{icon("menu",22)}Menu</a>')
    uname = ""
    try: uname = ("@" + u["username"]) if u and u["username"] else ""
    except Exception: uname = ""
    top = (f'{avatar_html(u)}<div style="min-width:0"><div class=welc>Welcome, {esc(u["name"] or "Member")}</div>'
           f'<div class=sub>{esc(setting(c,"welcome"))}</div>'
           f'<div class=sub>{esc(uname + " · " if uname else "")}ID: {esc(u["telegram_id"] or u["id"])}</div></div>'
           f'<div class=balpill>{money(u["balance"])}</div>') if u else \
          (f'<div class=logo>{icon("globe",24)}</div><div><h1>{name}</h1>'
           f'<div class=sub>{esc(setting(c,"welcome"))}</div></div>')
    return f"""<!doctype html><html lang=bn><head><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'><meta name=csrf content="{csrf_token()}"><title>{esc(title)} | {name}</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script><style>{CSS}{theme_css(u)}</style></head><body>
<div class=wrap><div class=top>{top}</div>
{f'<div class=notice>{esc(ann)}</div>' if ann else ''}
{f'<div class=ok>{esc(msg)}</div>' if msg else ''}{f'<div class=err>{esc(err)}</div>' if err else ''}
{body}</div>{drawer}<nav class=nav>{nav}</nav>
<script>
{TG_LOGIN_JS}
document.addEventListener('contextmenu',function(e){{e.preventDefault();}});
document.addEventListener('keydown',function(e){{if(e.key=='F12'||(e.ctrlKey&&['u','U','s','S'].includes(e.key)))e.preventDefault();}});
(function(){{var m=document.querySelector('meta[name=csrf]');if(!m||!m.content)return;
document.querySelectorAll('form[method=post],form[method=POST]').forEach(function(f){{
var i=document.createElement('input');i.type='hidden';i.name='_csrf';i.value=m.content;f.appendChild(i);}});}})();
var mb=document.getElementById('menuBtn');if(mb)mb.onclick=function(e){{e.preventDefault();document.getElementById('drawer').classList.add('open');}};
function copyTxt(t){{navigator.clipboard&&navigator.clipboard.writeText(t);alert('Copy hoyeche: '+t);}}
function _b64(buf){{var b=new Uint8Array(buf),s='';for(var i=0;i<b.length;i+=8192)s+=String.fromCharCode.apply(null,b.subarray(i,i+8192));return btoa(s);}}
async function hostingCreate(btn){{
  var box=btn.closest('.hostbox'),msg=box.querySelector('.hmsg');
  var name=(box.querySelector('.hname').value||'').trim();
  var files=[].slice.call(box.querySelector('.hfiles').files||[]);
  if(!name){{msg.textContent='আগে সাইটের নাম দাও।';return;}}
  if(!files.length){{msg.textContent='ZIP বা coding ফাইল সিলেক্ট করো।';return;}}
  var total=files.reduce(function(a,f){{return a+f.size;}},0);
  if(total>11*1024*1024){{msg.textContent='মোট 11 MB-এর বেশি হবে না।';return;}}
  btn.disabled=true;msg.style.color='';msg.textContent='Upload হচ্ছে...';
  try{{
    var payload;
    if(files.length==1&&/[.]zip$/i.test(files[0].name)){{
      payload={{name:name,zip:true,data:_b64(await files[0].arrayBuffer())}};
    }}else{{
      var arr=[];
      for(var i=0;i<files.length;i++)arr.push({{path:files[i].webkitRelativePath||files[i].name,
        data:_b64(await files[i].arrayBuffer())}});
      payload={{name:name,files:arr}};
    }}
    var csrf=(document.querySelector('meta[name=csrf]')||{{}}).content||'';
    var r=await fetch('/hosting/create',{{method:'POST',
      headers:{{'Content-Type':'application/json','X-CSRF':csrf}},body:JSON.stringify(payload)}});
    var j=await r.json().catch(function(){{return {{}};}});
    if(!r.ok||!j.ok)throw new Error(j.msg||'Hosting হয়নি, আবার চেষ্টা করো।');
    msg.textContent='হয়ে গেছে! Member লিংক: '+(j.member_link||j.link)+(j.admin_link?' | Admin লিংক: '+j.admin_link:'');
    setTimeout(function(){{location.href='/sites?msg='+encodeURIComponent('Hosting তৈরি! Member: '+(j.member_link||j.link)+(j.admin_link?' Admin: '+j.admin_link:''));}},1600);
  }}catch(e){{msg.style.color='#be123c';msg.textContent=e.message;btn.disabled=false;}}
}}
</script></body></html>"""

ADMIN_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&display=swap');
*{box-sizing:border-box;font-family:'Hind Siliguri',system-ui,sans-serif;-webkit-tap-highlight-color:transparent}
body{margin:0;background:#f4f7ff;color:#12244d;min-height:100vh}
.aside{position:fixed;left:0;top:0;bottom:0;width:248px;background:#fff;border-right:1px solid #e3ebff;padding:16px 13px;overflow:auto;z-index:60;transition:transform .25s}
.abrand{display:flex;align-items:center;gap:10px;padding:4px 6px 14px;border-bottom:1px solid #e3ebff;margin-bottom:10px}
.alogo{width:42px;height:42px;border-radius:13px;background:linear-gradient(135deg,#155eef,#7c3aed);color:#fff;display:grid;place-items:center;flex:none;box-shadow:0 6px 14px rgba(21,94,239,.3)}
.abrand b{font-size:16px;line-height:1.2}.abrand span{display:block;font-size:11.5px;color:#e2136e;font-weight:700;letter-spacing:.6px}
.agroup{font-size:11px;font-weight:700;letter-spacing:1px;color:#94a6c9;margin:15px 8px 6px}
.aside a{display:flex;align-items:center;gap:10px;color:#12244d;text-decoration:none;padding:10px;border-radius:13px;margin:3px 0;font-weight:600;font-size:14px}
.aside a i{width:32px;height:32px;border-radius:10px;display:grid;place-items:center;font-style:normal;color:#fff;flex:none}
.aside a.act{background:#e8f0ff;color:#0b3fa8;border:1px solid #c7dbff}
.amain{margin-left:248px;padding:0 16px 40px}
.atop{position:sticky;top:0;background:rgba(244,247,255,.94);backdrop-filter:blur(8px);display:flex;align-items:center;gap:10px;padding:14px 2px;z-index:40}
.atop h1{font-size:19px;margin:0}.abadge{background:linear-gradient(90deg,#e2136e,#f5a623);color:#fff;font-size:11px;font-weight:700;padding:4px 11px;border-radius:99px}
.menuBtn{display:none;background:#fff;border:1px solid #d7e2f7;color:#155eef;border-radius:11px;padding:7px 11px;cursor:pointer;box-shadow:none}
.scrim{display:none}
.acontent{max-width:760px;margin:auto}
.card{background:#fff;border:1px solid #e3ebff;border-radius:19px;padding:16px;margin:11px 0;box-shadow:0 4px 18px rgba(20,50,120,.07)}
h2{font-size:18px;margin:8px 0}h3{margin:6px 0;font-size:16px}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:11px 0}
.stat{background:#fff;border:1px solid #e3ebff;border-radius:17px;padding:13px;box-shadow:0 4px 16px rgba(20,50,120,.06)}
.stat .ic{width:36px;height:36px;border-radius:11px;display:grid;place-items:center;margin-bottom:8px;color:#fff}
.stat b{font-size:18px;display:block;line-height:1.2}.stat span{font-size:12px;color:#68779c}
.i1{background:linear-gradient(135deg,#ffd23e,#f5a623);color:#5c3d00!important}.i2{background:linear-gradient(135deg,#38b6ff,#155eef)}
.i3{background:linear-gradient(135deg,#00c853,#047857)}.i4{background:linear-gradient(135deg,#fb923c,#ea580c)}
.i5{background:linear-gradient(135deg,#f43f8e,#c2185b)}.i6{background:linear-gradient(135deg,#7c3aed,#155eef)}
input,textarea,select{width:100%;padding:12px 14px;border-radius:13px;border:1.5px solid #d7e2f7;background:#fbfcff;color:#12244d;margin:5px 0 11px;font-size:14.5px}
input:focus,textarea:focus,select:focus{outline:2px solid #155eef;border-color:transparent;background:#fff}
button,.btn{display:inline-flex;gap:7px;align-items:center;justify-content:center;background:linear-gradient(90deg,#155eef,#7c3aed);color:#fff;border:0;padding:10px 16px;border-radius:12px;font-weight:700;cursor:pointer;text-decoration:none;font-size:14px;margin:3px 2px;box-shadow:0 6px 16px rgba(21,94,239,.28);transition:transform .08s}
button:active,.btn:active{transform:scale(.96)}
.bigbtn{width:100%;padding:14px;font-size:15.5px;text-align:center}
.btn2{background:linear-gradient(90deg,#38b6ff,#155eef);box-shadow:0 6px 16px rgba(56,182,255,.32)}
.btn3{background:linear-gradient(90deg,#00c853,#047857);box-shadow:0 6px 16px rgba(0,200,83,.3)}
.btng{background:linear-gradient(90deg,#fb923c,#ea580c);box-shadow:0 6px 16px rgba(251,146,60,.32)}
.btnr{background:linear-gradient(90deg,#ef4444,#e11d48);box-shadow:0 6px 16px rgba(239,68,68,.3)}
.btnp{background:linear-gradient(90deg,#f43f8e,#c2185b);box-shadow:0 6px 16px rgba(244,63,142,.3)}
.btns{background:#eef3ff;color:#12244d;border:1.5px solid #d7e2f7;box-shadow:none}
a{color:#155eef}.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.small{font-size:12.5px;color:#68779c}.badge{display:inline-block;padding:2px 10px;border-radius:99px;font-size:12px;font-weight:700}
.on{background:#dcfce7;color:#047857}.off{background:#ffe4e6;color:#be123c}.pend{background:#fef3c7;color:#b45309}
.err{background:#fff1f2;border:1px solid #fda4af;color:#9f1239;border-radius:14px;padding:11px 14px;margin:10px 0}
.ok{background:#ecfdf5;border:1px solid #6ee7b7;color:#065f46;border-radius:14px;padding:11px 14px;margin:10px 0}
label{font-size:13.5px;font-weight:600;color:#33456e}.switch{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid #e3ebff}
.switch input{width:auto;transform:scale(1.35);accent-color:#155eef}
.mono{word-break:break-all;font-size:13px}
.paylogo-sm{width:40px;height:40px;object-fit:contain;background:#fff;border-radius:10px;padding:3px;flex:none;border:1px solid #e3ebff}
.shortcuts{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:11px 0}
.shortcuts a{background:#fff;border:1px solid #e3ebff;border-radius:17px;padding:14px 10px;text-align:center;text-decoration:none;color:#12244d;font-weight:700;font-size:13.5px;box-shadow:0 4px 16px rgba(20,50,120,.06)}
.shortcuts i{width:40px;height:40px;border-radius:13px;display:grid;place-items:center;margin:0 auto 8px;font-style:normal;color:#fff}
form.inline{display:inline}
@media(max-width:820px){.aside{transform:translateX(-105%);box-shadow:0 0 40px rgba(10,25,70,.25)}
.aside.open{transform:none}.amain{margin-left:0}.menuBtn{display:block}
.scrim.open{display:block;position:fixed;inset:0;background:rgba(10,25,70,.5);z-index:55}}
@media(max-width:430px){.grid,.shortcuts{grid-template-columns:repeat(2,1fr)}}
"""

ADMIN_MENU = [
    ("MAIN", [("dash", "chart", "i6", "Dashboard"), ("users", "users", "i1", "Users"),
              ("sites", "globe", "i2", "সব Sites"), ("cpanel", "server", "i3", "cPanel Sites"),
              ("bots", "bot", "i5", "Bot Hosting")]),
    ("PLAN", [("plans", "crown", "i1", "Plans"), ("plan-sales", "sales", "i4", "Plan Sales")]),
    ("REFER / GIFT", [("refer", "gift", "i5", "Refer Setting"),
                      ("gift", "gift", "i1", "Gift Code")]),
    ("DEPOSIT", [("deposits", "banknote", "i5", "Deposits"), ("auto-deposit", "bolt", "i3", "Auto Deposit"),
                 ("manual-deposit", "card", "i4", "Manual Deposit")]),
    ("SYSTEM", [("notify", "megaphone", "i4", "Hosting Notice"),
                ("force-join", "megaphone", "i5", "Force Join Channel"),
                ("settings", "sliders", "i6", "Welcome / Site Setting"), ("bot", "bot", "i2", "Mini Bot")]),
]
ADMIN_TITLES = {k: t for _, items in ADMIN_MENU for k, _, _, t in items}

def admin_page(c, tab, body, msg="", err=""):
    """Admin Panel সম্পূর্ণ আলাদা page: সাদা design, side menu, member nav নেই।"""
    if tab == "deposit-set": tab = "auto-deposit"
    if tab not in ADMIN_TITLES: tab = "dash"
    menu = ""
    for group, items in ADMIN_MENU:
        menu += f'<div class=agroup>{group}</div>'
        for k, ic, cls, t in items:
            menu += f'<a class="{"act" if tab==k else ""}" href="/admin?tab={k}"><i class={cls}>{icon(ic,17)}</i>{t}</a>'
    name = esc(setting(c, "site_name"))
    return f"""<!doctype html><html lang=bn><head><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'><meta name=csrf content="{csrf_token()}"><title>Admin Panel | {name}</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script><style>{ADMIN_CSS}</style></head><body>
<div class=scrim id=scrim onclick="toggleSide(0)"></div>
<aside class=aside id=aside><div class=abrand><div class=alogo>{icon("shield",22)}</div>
<div><b>{name}</b><span>ADMIN PANEL</span></div></div>{menu}
<div class=agroup>MEMBER</div><a href="/"><i class=i6>{icon("home",17)}</i>Member Panel</a></aside>
<div class=amain><div class=atop><button class=menuBtn onclick="toggleSide(1)">{icon("menu",20)}</button>
<h1>{esc(ADMIN_TITLES[tab])}</h1><span class=abadge>ADMIN</span></div>
<div class=acontent>{f'<div class=ok>{esc(msg)}</div>' if msg else ''}{f'<div class=err>{esc(err)}</div>' if err else ''}{body}</div></div>
<script>{TG_LOGIN_JS}
function toggleSide(o){{document.getElementById('aside').classList.toggle('open',!!o);
document.getElementById('scrim').classList.toggle('open',!!o);}}
document.addEventListener('contextmenu',function(e){{e.preventDefault();}});
document.addEventListener('keydown',function(e){{if(e.key=='F12'||(e.ctrlKey&&['u','U','s','S'].includes(e.key)))e.preventDefault();}});
(function(){{var m=document.querySelector('meta[name=csrf]');if(!m||!m.content)return;
document.querySelectorAll('form[method=post],form[method=POST]').forEach(function(f){{
var i=document.createElement('input');i.type='hidden';i.name='_csrf';i.value=m.content;f.appendChild(i);}});}})();</script></body></html>"""


CPANEL_CSS = ADMIN_CSS + """
.amain{padding-bottom:104px}
.nav{position:fixed;left:50%;transform:translateX(-50%);width:min(560px,100%);bottom:0;background:rgba(255,255,255,.97);border-top:1px solid #e3ebff;display:flex;justify-content:space-around;padding:8px 6px calc(8px + env(safe-area-inset-bottom));z-index:50;box-shadow:0 -4px 20px rgba(20,50,120,.08)}
.nav a{color:#68779c;text-decoration:none;font-size:12px;text-align:center;padding:6px 34px;border-radius:14px;font-weight:700}
.nav a svg{display:block;margin:0 auto 2px}
.nav a.act{color:#fff;background:linear-gradient(120deg,#155eef,#7c3aed);box-shadow:0 6px 16px rgba(21,94,239,.35)}
@media(min-width:821px){.nav{left:calc(248px + (100% - 248px)/2);width:min(760px,calc(100% - 280px));border:1px solid #e3ebff;border-bottom:0;border-radius:18px 18px 0 0}}
.hero{background:linear-gradient(120deg,#047857,#155eef 65%,#7c3aed);border-radius:22px;padding:20px;margin:11px 0;position:relative;overflow:hidden;box-shadow:0 10px 26px rgba(4,120,87,.3);color:#fff}
.hero .lab{font-size:14px;color:#bbf7d0;font-weight:600}.hero .amt{font-size:27px;font-weight:700;line-height:1.2;margin:2px 0 12px;color:#fff}
.wbtn{background:linear-gradient(90deg,#ffd23e,#f5a623);color:#5c3d00!important;padding:9px 17px;border-radius:12px;font-weight:700;text-decoration:none;font-size:14px;display:inline-flex;gap:7px;align-items:center}
.progress{height:9px;background:rgba(255,255,255,.3);border-radius:99px;overflow:hidden;margin:10px 0 2px}
.progress i{display:block;height:100%;background:linear-gradient(90deg,#ffd23e,#f5a623);border-radius:99px}
.plancard{background:#fff;border:1.5px solid #d7e2f7;border-radius:20px;padding:17px;margin:11px 0;box-shadow:0 4px 18px rgba(20,50,120,.07)}
.plancard .pname{font-size:15px;font-weight:700;color:#047857;display:flex;gap:8px;align-items:center}
.plancard .pprice{font-size:32px;font-weight:700;line-height:1.2}.plancard .pprice span{font-size:14px;color:#68779c;font-weight:600}
.pfeat{display:flex;gap:8px;align-items:center;font-size:14px;margin:6px 0;color:#33456e}.pfeat svg{color:#00a86b;flex:none}
.grid2{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin:11px 0}
.sec{display:flex;align-items:center;gap:10px;margin:4px 0 8px}.sec .ic{width:36px;height:36px;border-radius:11px;display:grid;place-items:center;color:#fff}
.cavatar{width:42px;height:42px;border-radius:13px;overflow:hidden;position:relative;background:linear-gradient(135deg,#00c853,#047857);color:#fff;display:grid;place-items:center;font-weight:700;font-size:18px;flex:none}
.cavatar img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}
@media(max-width:430px){.grid2{grid-template-columns:1fr}}
"""

def welcome_banner(c, u, kind):
    if kind == "bot":
        txt, grad, bord, btncls, label = setting(c,"bot_welcome"), "linear-gradient(120deg,#fdf2f8,#eef2ff)", "#f9a8d4", "btnp", "Bot Hosting"
    else:
        txt, grad, bord, btncls, label = setting(c,"cpanel_welcome"), "linear-gradient(120deg,#ecfdf5,#eff6ff)", "#6ee7b7", "btn3", "cPanel"
    nm = esc(", " + (u["name"] or "Member")) if u else ""
    return (f'<div class=card style="background:{grad};border-color:{bord}">'
            f'<b>Welcome to {label}{nm}</b>'
            f'<p class=small style="color:#33456e;font-size:13.5px;margin:6px 0 4px">{esc(txt)}</p>'
            f'<p class=small style="color:#33456e;font-size:13.5px;margin:0 0 10px">'
            f'আপনি এখন {label}-এ আছেন। Home বাটন চাপ দিয়ে Home-এ, '
            f'বা Member Panel বাটন চাপ দিয়ে Member Panel-এ যেতে পারেন।</p>'
            f'<div class=row><a class="btn {btncls}" href="/">{icon("home",16)}Member Panel</a>'
            f'<a class="btn btn2" href="/">{icon("home",16)}Home</a>'
            f'<a class="btn btng" href=/plan>{icon("crown",16)}Plan</a></div></div>')

def bottom_home_menu():
    """cPanel / Bot Hosting আলাদা page-এর নিচে Home + Menu (Menu = side menu খুলবে)।"""
    return (f'<nav class=nav><a href="/">{icon("home",22)}Home</a>'
            f'<a href="#" onclick="toggleSide(1);return false;">{icon("menu",22)}Menu</a></nav>')

def cpanel_page(c, u, title, body, tab="home", msg="", err="", pid=""):
    """cPanel সম্পূর্ণ আলাদা page: সাদা design, side menu, নিচে Home+Menu, Admin menu নেই।
    File Manager-ও এই আলাদা page-এর ভিতরেই চলবে।"""
    name = esc(setting(c, "site_name"))
    _src = avatar_src(u)
    _img = f'<img src="{esc(_src)}" alt="" referrerpolicy=no-referrer onerror="this.remove()">' if _src else ""
    av = f'<div class=cavatar>{esc(((u["name"] if u else "") or "C")[:1].upper())}{_img}</div>'
    def link(href, ic, cls, text, key):
        return f'<a class="{"act" if tab==key else ""}" href="{href}"><i class={cls}>{icon(ic,17)}</i>{text}</a>'
    menu = '<div class=agroup>CPANEL</div>'
    menu += link("/cpanel", "server", "i3", "Dashboard", "home")
    menu += link("/cpanel/my", "globe", "i2", "আমার সাইট", "sites")
    menu += link("/cpanel/new", "plus", "i3", "নতুন সাইট তৈরি", "create")
    # Prottek site-er File Manager side menu-te alada button
    try:
        projects = c.execute("SELECT id,name,enabled FROM cpanel_projects WHERE user_id=? AND COALESCE(kind,'cpanel')='cpanel' ORDER BY created DESC LIMIT 20",
                             (u["id"],)).fetchall() if u else []
    except Exception:
        projects = []
    if projects:
        menu += '<div class=agroup>FILE MANAGER</div>'
        for pr in projects:
            act = "act" if pid and pid == pr["id"] else ""
            menu += (f'<a class="{act}" href="/cpanel/{pr["id"]}"><i class=i1>{icon("folder",17)}</i>'
                     f'<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{esc(pr["name"])}</span></a>')
    menu += '<div class=agroup>PLAN</div>'
    menu += link("/plan", "crown", "i1", "Plan", "plan")
    menu += link("/deposit/auto-pay", "bolt", "i3", "Auto Pay", "deposit")
    menu += link("/deposit/manual-pay", "card", "i4", "Manually Pay", "manual")
    menu += '<div class=agroup>অন্য Panel</div>'
    menu += link("/", "home", "i6", "Member Panel", "member")
    menu += link("/appearance", "sliders", "i5", "Colour / Effect", "appearance")
    uname = ""
    try: uname = ("@" + u["username"]) if u and u["username"] else ""
    except Exception: uname = ""
    return f"""<!doctype html><html lang=bn><head><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'><meta name=csrf content="{csrf_token()}"><title>cPanel — {esc(title)} | {name}</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script><style>{CPANEL_CSS}{theme_css(u)}</style></head><body>
<div class=scrim id=scrim onclick="toggleSide(0)"></div>
<aside class=aside id=aside><div class=abrand>{av}
<div style="min-width:0"><b>{esc(u["name"] or "Member") if u else name}</b><span style="color:#047857">CPANEL</span>
<div class=small>{esc(uname + " · " if uname else "")}ID: {esc(u["telegram_id"] or u["id"]) if u else ""}</div></div></div>{menu}</aside>
<div class=amain><div class=atop><button class=menuBtn onclick="toggleSide(1)">{icon("menu",20)}</button>
<h1>{esc(title)}</h1><span class=abadge style="background:linear-gradient(90deg,#00c853,#047857)">cPanel</span></div>
<div class=acontent>{welcome_banner(c,u,"cpanel")}{f'<div class=ok>{esc(msg)}</div>' if msg else ''}{f'<div class=err>{esc(err)}</div>' if err else ''}{body}</div></div>{bottom_home_menu()}
<script>{TG_LOGIN_JS}
function toggleSide(o){{document.getElementById('aside').classList.toggle('open',!!o);
document.getElementById('scrim').classList.toggle('open',!!o);}}
document.addEventListener('contextmenu',function(e){{e.preventDefault();}});
document.addEventListener('keydown',function(e){{if(e.key=='F12'||(e.ctrlKey&&['u','U','s','S'].includes(e.key)))e.preventDefault();}});
(function(){{var m=document.querySelector('meta[name=csrf]');if(!m||!m.content)return;
document.querySelectorAll('form[method=post],form[method=POST]').forEach(function(f){{
var i=document.createElement('input');i.type='hidden';i.name='_csrf';i.value=m.content;f.appendChild(i);}});}})();
function copyTxt(t){{navigator.clipboard&&navigator.clipboard.writeText(t);alert('Copy hoyeche: '+t);}}
</script></body></html>"""


BOT_CSS = CPANEL_CSS + """
.hero{background:linear-gradient(120deg,#c2185b,#7c3aed 60%,#155eef);box-shadow:0 10px 26px rgba(194,24,91,.3)}
.hero .lab{color:#ffd6e8}
.plancard .pname{color:#c2185b}
pre.log{background:#0b1020;color:#d7e2f7;border-radius:16px;padding:14px;font-size:12px;line-height:1.55;
white-space:pre-wrap;word-break:break-all;max-height:420px;overflow:auto;margin:8px 0}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px;vertical-align:-1px}
.dot.run{background:#00c853;box-shadow:0 0 0 4px #dcfce7}.dot.stop{background:#94a6c9;box-shadow:0 0 0 4px #e6edfb}
.dot.err{background:#ef4444;box-shadow:0 0 0 4px #ffe4e6}
.upload{border:1.5px dashed #f43f8e;background:#fff1f7;border-radius:16px;padding:20px;text-align:center;margin:6px 0 12px;cursor:pointer}
.upload b{display:block;font-size:15.5px}.upload span{font-size:12.5px;color:#68779c}
textarea.code{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:13px}
"""

def bot_page(c, u, title, body, tab="home", msg="", err="", pid=""):
    """Bot Hosting সম্পূর্ণ আলাদা page: mini app-এর মধ্যে নতুন page, সাদা design,
    side menu, নিচে Home+Menu, Admin menu নেই।"""
    name = esc(setting(c, "site_name"))
    _src = avatar_src(u)
    _img = f'<img src="{esc(_src)}" alt="" referrerpolicy=no-referrer onerror="this.remove()">' if _src else ""
    av = f'<div class=cavatar style="background:linear-gradient(135deg,#f43f8e,#c2185b)">{esc(((u["name"] if u else "") or "B")[:1].upper())}{_img}</div>'
    def link(href, ic, cls, text, key):
        return f'<a class="{"act" if tab==key else ""}" href="{href}"><i class={cls}>{icon(ic,17)}</i>{text}</a>'
    menu = '<div class=agroup>BOT HOSTING</div>'
    menu += link("/bot", "bot", "i5", "Dashboard", "home")
    menu += link("/bot/my", "layers", "i6", "আমার Bot", "bots")
    menu += link("/bot/new", "plus", "i3", "নতুন Bot তৈরি", "create")
    try:
        projects = c.execute("SELECT id,name,status FROM bot_projects WHERE user_id=? ORDER BY created DESC LIMIT 20",
                             (u["id"],)).fetchall() if u else []
    except Exception:
        projects = []
    if projects:
        menu += '<div class=agroup>আমার BOT</div>'
        for pr in projects:
            act = "act" if pid and pid == pr["id"] else ""
            st = bot_live_status(pr)
            menu += (f'<a class="{act}" href="/bot/{pr["id"]}"><i class=i5>{icon("bot",17)}</i>'
                     f'<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1">{esc(pr["name"])}</span>'
                     f'<span class="badge {"on" if st=="running" else ("off" if st=="error" else "pend")}">'
                     f'{"ON" if st=="running" else ("Error" if st=="error" else "OFF")}</span></a>')
    menu += '<div class=agroup>PLAN</div>'
    menu += link("/plan", "crown", "i1", "Plan", "plan")
    menu += link("/deposit/auto-pay", "bolt", "i3", "Auto Pay", "deposit")
    menu += link("/deposit/manual-pay", "card", "i4", "Manually Pay", "manual")
    menu += '<div class=agroup>অন্য Panel</div>'
    menu += link("/", "home", "i6", "Member Panel", "member")
    menu += link("/cpanel", "server", "i3", "cPanel", "cpanel")
    menu += link("/appearance", "sliders", "i5", "Colour / Effect", "appearance")
    uname = ""
    try: uname = ("@" + u["username"]) if u and u["username"] else ""
    except Exception: uname = ""
    return f"""<!doctype html><html lang=bn><head><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'><meta name=csrf content="{csrf_token()}"><title>Bot Hosting — {esc(title)} | {name}</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script><style>{BOT_CSS}{theme_css(u)}</style></head><body>
<div class=scrim id=scrim onclick="toggleSide(0)"></div>
<aside class=aside id=aside><div class=abrand>{av}
<div style="min-width:0"><b>{esc(u["name"] or "Member") if u else name}</b><span style="color:#c2185b">BOT HOSTING</span>
<div class=small>{esc(uname + " · " if uname else "")}ID: {esc(u["telegram_id"] or u["id"]) if u else ""}</div></div></div>{menu}</aside>
<div class=amain><div class=atop><button class=menuBtn onclick="toggleSide(1)">{icon("menu",20)}</button>
<h1>{esc(title)}</h1><span class=abadge style="background:linear-gradient(90deg,#f43f8e,#c2185b)">Bot Hosting</span></div>
<div class=acontent>{welcome_banner(c,u,"bot")}{f'<div class=ok>{esc(msg)}</div>' if msg else ''}{f'<div class=err>{esc(err)}</div>' if err else ''}{body}</div></div>{bottom_home_menu()}
<script>{TG_LOGIN_JS}
function toggleSide(o){{document.getElementById('aside').classList.toggle('open',!!o);
document.getElementById('scrim').classList.toggle('open',!!o);}}
document.addEventListener('contextmenu',function(e){{e.preventDefault();}});
document.addEventListener('keydown',function(e){{if(e.key=='F12'||(e.ctrlKey&&['u','U','s','S'].includes(e.key)))e.preventDefault();}});
(function(){{var m=document.querySelector('meta[name=csrf]');if(!m||!m.content)return;
document.querySelectorAll('form[method=post],form[method=POST]').forEach(function(f){{
var i=document.createElement('input');i.type='hidden';i.name='_csrf';i.value=m.content;f.appendChild(i);}});}})();
function copyTxt(t){{navigator.clipboard&&navigator.clipboard.writeText(t);alert('Copy hoyeche: '+t);}}
function _b64(buf){{var b=new Uint8Array(buf),s='';for(var i=0;i<b.length;i+=8192)s+=String.fromCharCode.apply(null,b.subarray(i,i+8192));return btoa(s);}}
async function _botFiles(box){{
  var files=[].slice.call(box.querySelector('.bfiles').files||[]);
  if(!files.length)throw new Error('ZIP বা Python ফাইল সিলেক্ট করো।');
  var total=files.reduce(function(a,f){{return a+f.size;}},0);
  if(total>11*1024*1024)throw new Error('মোট 11 MB-এর বেশি হবে না।');
  if(files.length==1&&/[.]zip$/i.test(files[0].name))
    return {{zip:true,data:_b64(await files[0].arrayBuffer())}};
  var arr=[];
  for(var i=0;i<files.length;i++)arr.push({{path:files[i].webkitRelativePath||files[i].name,
    data:_b64(await files[i].arrayBuffer())}});
  return {{files:arr}};
}}
async function botCreate(btn){{
  var box=btn.closest('.botbox'),msg=box.querySelector('.bmsg');
  var name=(box.querySelector('.bname').value||'').trim();
  if(!name){{msg.style.color='#be123c';msg.textContent='আগে bot-এর নাম দাও।';return;}}
  btn.disabled=true;msg.style.color='';msg.textContent='Upload হচ্ছে...';
  try{{
    var payload=await _botFiles(box);
    payload.name=name;
    payload.bot_token=(box.querySelector('.btoken').value||'').trim();
    payload.env=box.querySelector('.benv').value||'';
    payload.start=box.querySelector('.bstart').checked;
    var csrf=(document.querySelector('meta[name=csrf]')||{{}}).content||'';
    var r=await fetch('/bot/create',{{method:'POST',
      headers:{{'Content-Type':'application/json','X-CSRF':csrf}},body:JSON.stringify(payload)}});
    var j=await r.json().catch(function(){{return {{}};}});
    if(!r.ok||!j.ok)throw new Error(j.msg||'Bot তৈরি হয়নি, আবার চেষ্টা করো।');
    msg.textContent=j.msg||'Bot তৈরি হয়েছে!';
    setTimeout(function(){{location.href='/bot/'+j.id;}},700);
  }}catch(e){{msg.style.color='#be123c';msg.textContent=e.message;btn.disabled=false;}}
}}
async function botUpload(btn,pid){{
  var box=btn.closest('.botbox'),msg=box.querySelector('.bmsg');
  if(!confirm('নতুন ফাইল দিলে পুরনো সব ফাইল বদলে যাবে। ঠিক আছে?'))return;
  btn.disabled=true;msg.style.color='';msg.textContent='Upload হচ্ছে...';
  try{{
    var payload=await _botFiles(box);
    var csrf=(document.querySelector('meta[name=csrf]')||{{}}).content||'';
    var r=await fetch('/bot/'+pid+'/upload',{{method:'POST',
      headers:{{'Content-Type':'application/json','X-CSRF':csrf}},body:JSON.stringify(payload)}});
    var j=await r.json().catch(function(){{return {{}};}});
    if(!r.ok||!j.ok)throw new Error(j.msg||'Upload হয়নি, আবার চেষ্টা করো।');
    msg.textContent=j.msg||'ফাইল update হয়েছে!';
    setTimeout(function(){{location.reload();}},700);
  }}catch(e){{msg.style.color='#be123c';msg.textContent=e.message;btn.disabled=false;}}
}}
</script></body></html>"""


TG_LOGIN_JS = """try{var tg=window.Telegram&&Telegram.WebApp;if(tg){tg.ready();tg.expand();
if(tg.initData){var _la=0;try{_la=+sessionStorage.getItem('tg_login_at')||0}catch(e){}
if(Date.now()-_la>600000){try{sessionStorage.setItem('tg_login_at',Date.now())}catch(e){}
var sp=(tg.initDataUnsafe&&tg.initDataUnsafe.start_param)||'';
fetch('/api/tg-login',{method:'POST',headers:{'Content-Type':'application/json'},
body:JSON.stringify({initData:tg.initData,start_param:sp})}).catch(function(){});}}}}catch(e){}"""

def gate_html(c, msg=""):
    """Telegram chara (Chrome) khulle shudhu ei chhoto block/loader page jabe.
    Panel-er design/coding ekhane nai. Mini bot-er vitore hole initData diye
    auto login hoye asol panel reload hobe."""
    bot_un = ""
    try: bot_un = setting(c, "bot_username") if c else ""
    except Exception: bot_un = ""
    bot_btn = (f'<a class=b href="https://t.me/{esc(bot_un)}">Telegram বট খোলো</a>'
               if bot_un else "")
    return f"""<!doctype html><html lang=bn><head><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'><title>DeployX</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>body{{margin:0;font-family:sans-serif;background:#f4f7ff;color:#12244d;display:flex;
min-height:100vh;align-items:center;justify-content:center;padding:20px;box-sizing:border-box}}
.c{{background:#fff;border:1px solid #e3ebff;border-radius:20px;padding:30px 24px;max-width:340px;
text-align:center;box-shadow:0 8px 30px rgba(20,50,120,.1)}}
.s{{width:40px;height:40px;border:4px solid #dbe7ff;border-top-color:#155eef;border-radius:50%;
margin:0 auto 14px;animation:r .8s linear infinite}}@keyframes r{{to{{transform:rotate(360deg)}}}}
h2{{margin:6px 0;font-size:19px}}p{{color:#68779c;font-size:14px;line-height:1.6}}
.b{{display:inline-block;margin-top:10px;background:linear-gradient(90deg,#155eef,#7c3aed);color:#fff;
text-decoration:none;font-weight:700;padding:12px 22px;border-radius:13px}}</style></head><body>
<div class=c><div class=s id=sp></div><h2 id=t>একটু অপেক্ষা করো</h2>
<p id=m>{esc(msg) if msg else 'Telegram থেকে খুলছি…'}</p>{bot_btn}</div><script>
document.addEventListener('contextmenu',function(e){{e.preventDefault()}});
document.addEventListener('keydown',function(e){{if(e.key=='F12'||(e.ctrlKey&&['u','U','s','S'].includes(e.key)))e.preventDefault()}});
function block(){{document.getElementById('sp').style.display='none';
document.getElementById('t').textContent='শুধু Telegram Mini Bot থেকে খুলবে';
document.getElementById('m').innerHTML='এই Panel Chrome / browser-এ খুলবে না।<br>Telegram বটে /start দিয়ে Member Panel খোলো।';}}
try{{var tg=window.Telegram&&Telegram.WebApp;
if(tg&&tg.initData){{tg.ready();tg.expand();
var sp=(tg.initDataUnsafe&&tg.initDataUnsafe.start_param)||'';
fetch('/api/tg-login',{{method:'POST',headers:{{'Content-Type':'application/json'}},
body:JSON.stringify({{initData:tg.initData,start_param:sp}})}})
.then(function(r){{return r.json()}}).then(function(d){{
if(d.ok){{try{{sessionStorage.setItem('tg_login_at',Date.now())}}catch(e){{}} location.reload();}}
else block();}}).catch(block);
}}else block();
}}catch(e){{block();}}
</script></body></html>"""

_rate = {}
# --- Site loader token: /s/<id> shudhu loader, coding server theke encoded chunk-e ashe ---
_used_nonces = {}
def _loader_secret(c):
    r = c.execute("SELECT v FROM settings WHERE k='loader_secret'").fetchone()
    if r and r["v"]: return r["v"]
    v = secrets.token_hex(32)
    c.execute("INSERT OR REPLACE INTO settings VALUES('loader_secret',?)", (v,)); c.commit()
    return v
def _make_site_token(c, sid):
    exp = int(time.time()) + 120
    nonce = secrets.token_hex(12)
    subj = base64.urlsafe_b64encode(str(sid).encode()).decode().rstrip("=")
    sig = hmac.new(_loader_secret(c).encode(), f"{subj}.{exp}.{nonce}".encode(), hashlib.sha256).hexdigest()[:40]
    return f"{subj}.{exp}.{nonce}.{sig}"
def _check_site_token(c, tok):
    """Token thik + meyad ache + age babohar hoy ni hole sid, na hole None. Ekbar-i cholbe."""
    try:
        subj, exp, nonce, sig = str(tok or "").split(".")
        exp = int(exp)
        sid = base64.urlsafe_b64decode(subj + "=" * (-len(subj) % 4)).decode()
    except Exception:
        return None
    now = int(time.time())
    if exp < now or exp > now + 300: return None
    expect = hmac.new(_loader_secret(c).encode(), f"{subj}.{exp}.{nonce}".encode(), hashlib.sha256).hexdigest()[:40]
    if not hmac.compare_digest(sig, expect): return None
    for k in [k for k, e in _used_nonces.items() if e < now]: _used_nonces.pop(k, None)
    if nonce in _used_nonces: return None
    _used_nonces[nonce] = exp
    return sid
def _encode_site(html_text, nonce):
    """HTML-ke keystream diye XOR + base64, tarpor chunk ulta-palta kore sajano.
    Loader ulto kore page banay. View-source / network-e asol coding dekha jay na."""
    raw = html_text.encode()
    key = hashlib.sha256(("site:" + nonce).encode()).digest()
    enc = bytes(b ^ key[i % len(key)] for i, b in enumerate(raw))
    b64 = base64.b64encode(enc).decode()
    n = 8
    size = max(1, (len(b64) + n - 1) // n)
    chunks = [b64[i:i + size] for i in range(0, len(b64), size)] or [""]
    order = list(range(len(chunks)))
    # nonce theke deterministic shuffle, loader order array diye sajay
    seed = int(hashlib.sha256(nonce.encode()).hexdigest()[:8], 16)
    for i in range(len(order) - 1, 0, -1):
        seed = (seed * 1103515245 + 12345) & 0x7fffffff
        j = seed % (i + 1); order[i], order[j] = order[j], order[i]
    shuffled = [chunks[order[i]] for i in range(len(chunks))]
    # key ulto base64 kore alada field-e; loader soja kore ney
    k = base64.b64encode(key).decode()[::-1]
    return {"c": shuffled, "o": order, "k": k}


# ---------- cPanel (multi-file boro site hosting) ----------
# All coding hosting: khali HTML na, sob dhoroner coding/static file cholbe.
CPANEL_EXT = {"html","htm","xhtml","css","scss","sass","less","js","mjs","cjs","ts","tsx","jsx",
              "vue","svelte","json","jsonc","txt","xml","svg","png","jpg","jpeg","gif","webp","ico",
              "avif","bmp","tif","tiff","heic","woff","woff2","ttf","otf","eot","mp3","mp4","webm",
              "ogg","wav","m4a","mov","pdf","md","map","csv","tsv","wasm","php","py","rb","go","java",
              "c","h","cpp","cc","hpp","cs","swift","kt","kts","rs","sh","bash","zsh","bat","cmd","ps1",
              "sql","yml","yaml","toml","ini","cfg","conf","properties","gradle","dart","lua","pl","r",
              "asp","aspx","jsp","erb","twig","ejs","hbs","lock","gitignore","dockerignore","editorconfig",
              "zip","rar","7z","tar","gz","doc","docx","xls","xlsx","ppt","pptx","odt","apk","bin","dat"}
CPANEL_TEXT_EXT = {"html","htm","css","scss","sass","less","js","mjs","cjs","ts","tsx","jsx","vue",
                   "svelte","json","txt","xml","svg","md","csv","map","php","py","rb","go","java","c",
                   "cpp","cs","swift","kt","rs","sh","sql","yml","yaml","toml","ini","cfg","dart","lua"}
# Server code static hosting-e run hobe na; public link-e source-o deya hobe na.
SERVER_CODE_EXT = {"php","py","rb","go","java","c","cpp","cc","cs","swift","kt","rs","sh","bash",
                   "bat","cmd","ps1","pl","asp","aspx","jsp","erb","twig","sql"}
def fmt_bytes(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB": return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
def clean_rel_path(raw, allow_empty=False):
    """cPanel file path jachai: .. / lukano file / kharap okkhor cholbe na."""
    raw = unquote(str(raw or "")).replace("\\", "/").strip().strip("/")
    if not raw: return "" if allow_empty else None
    if len(raw) > 240: return None
    parts = []
    for part in raw.split("/"):
        part = part.strip()
        if not part or part in (".", "..") or part.startswith("."): return None
        if any(ord(ch) < 32 for ch in part) or re.search(r'[<>:"|?*]', part): return None
        parts.append(part[:80])
    return "/".join(parts) if parts else None
def cpanel_ext_ok(path):
    base = path.rsplit("/", 1)[-1]
    if "." not in base: return True  # LICENSE, Dockerfile, Makefile dhoroner file
    return base.rsplit(".", 1)[-1].lower() in CPANEL_EXT
def file_ext(path):
    base = path.rsplit("/", 1)[-1]
    return base.rsplit(".", 1)[-1].lower() if "." in base else ""
def cpanel_access(c, u):
    """Admin sobsomoy; member-er active plan-e cPanel ON + global ON thaklei khulbe."""
    if not u: return False
    if is_admin(u): return True
    return setting(c, "cpanel_on") == "1" and plan_info(c, u)["cpanel"]
def cpanel_storage_limit(c, u):
    """Byte-e limit, 0 = Unlimited (Admin / storage 0 deya plan)."""
    if is_admin(u): return 0
    mb = plan_info(c, u)["storage_mb"]
    return int(mb) * 1024 * 1024 if mb else 0
def cpanel_used(c, user_id):
    return c.execute("SELECT COALESCE(SUM(size),0) t FROM cpanel_files WHERE user_id=? AND is_dir=0",
                     (user_id,)).fetchone()["t"]
def total_site_count(c, user_id):
    return (c.execute("SELECT COUNT(*) n FROM sites WHERE user_id=?", (user_id,)).fetchone()["n"] +
            c.execute("SELECT COUNT(*) n FROM cpanel_projects WHERE user_id=?", (user_id,)).fetchone()["n"])
def make_loader(c, subject):
    """Mini-bot-er moto shudhu loader page: view-source-e asol HTML coding nai."""
    tok = _make_site_token(c, subject)
    return """<!doctype html><html><head><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'><title>Loading</title>
<style>body{margin:0;font-family:sans-serif;background:#0b1020;color:#fff;display:flex;min-height:100vh;align-items:center;justify-content:center}
.s{width:42px;height:42px;border:4px solid #ffffff33;border-top-color:#f5c542;border-radius:50%;animation:r .8s linear infinite}
@keyframes r{to{transform:rotate(360deg)}}</style></head><body><div class=s></div><script>
document.addEventListener('contextmenu',function(e){e.preventDefault()});
document.addEventListener('keydown',function(e){if(e.key=='F12'||(e.ctrlKey&&['u','U','s','S'].includes(e.key)))e.preventDefault()});
(function(){var _0x='__TOK__';
fetch('/api/site-load',{method:'POST',headers:{'Content-Type':'application/json','X-Load':'1'},
body:JSON.stringify({t:_0x})}).then(function(r){return r.json()}).then(function(j){
if(!j||!j.c)throw 0;
var _a=new Array(j.c.length);for(var i=0;i<j.c.length;i++)_a[j.o[i]]=j.c[i];
var _b=atob(_a.join('')),_k=atob(j.k.split('').reverse().join('')),_o='';
for(var i=0;i<_b.length;i++)_o+=String.fromCharCode(_b.charCodeAt(i)^_k.charCodeAt(i%_k.length));
var _h=decodeURIComponent(escape(_o));
var _g="<scr"+"ipt>document.addEventListener('contextmenu',function(e){e.preventDefault()});"+
"document.addEventListener('keydown',function(e){if(e.key=='F12'||(e.ctrlKey&&['u','U','s','S'].includes(e.key)))e.preventDefault()});</scr"+"ipt>";
if(/<head[^>]*>/i.test(_h))_h=_h.replace(/<head[^>]*>/i,function(m){return m+_g});
else _h=_g+_h;
document.open();document.write(_h);document.close();
}).catch(function(){document.body.innerHTML='<p style="padding:20px">Page load hoy ni, abar cheshta koro.</p>'});
})();</script></body></html>""".replace("__TOK__", tok)

# ---------- Bot Hosting (Python bot subprocess) ----------
BOT_ROOT = os.path.join(DATA, "bots")
BOT_EXT = {"py","txt","md","json","jsonc","yml","yaml","toml","ini","cfg","conf","csv","db","sqlite",
           "sqlite3","png","jpg","jpeg","gif","webp","ico","svg","mp3","mp4","ogg","wav","pdf",
           "html","htm","css","js","xml","lock","gitignore","env.example"}
BOT_TEXT_EXT = {"py","txt","md","json","yml","yaml","toml","ini","cfg","conf","csv","html","htm",
                "css","js","xml","lock"}
BOT_RESERVED_ENV = {"PATH","HOME","PYTHONPATH","PYTHONHOME","LD_PRELOAD","LD_LIBRARY_PATH",
                    "DYLD_INSERT_LIBRARIES","USER","LOGNAME","SHELL","PWD","OLDPWD","TMPDIR"}
_bot_procs = {}          # project_id -> {"proc":Popen,"started":ts,"restarts":[ts]}
_bot_lock = threading.Lock()

def bot_access(c, u):
    """Admin sobsomoy; member-er active plan-e Bot Hosting ON + global ON thaklei."""
    if not u: return False
    if is_admin(u): return True
    return setting(c, "bot_hosting_on") == "1" and plan_info(c, u)["bot"]
def bot_limit(c, u):
    """0 = Unlimited (Admin / limit 0 deya plan)."""
    if is_admin(u): return 0
    return plan_info(c, u)["bot_limit"]
def bot_count(c, user_id):
    return c.execute("SELECT COUNT(*) n FROM bot_projects WHERE user_id=?", (user_id,)).fetchone()["n"]
def bot_live_status(pr):
    with _bot_lock:
        ent = _bot_procs.get(pr["id"])
    if ent and ent["proc"].poll() is None: return "running"
    return pr["status"] if pr["status"] in ("error",) else "stopped"
def _bot_env_key(c):
    k = setting(c, "bot_env_key")
    if not k:
        k = secrets.token_hex(32); set_setting(c, "bot_env_key", k); c.commit()
    return bytes.fromhex(k)
def _env_crypt(c, text):
    # XOR keystream: DB-te token/env plain thakbe na, panel-eo masked.
    key = _bot_env_key(c); data = text.encode(); out = bytearray(); ctr = 0
    while len(out) < len(data):
        out += hashlib.sha256(key + ctr.to_bytes(4, "big")).digest(); ctr += 1
    return base64.b64encode(bytes(a ^ b for a, b in zip(data, out))).decode()
def bot_env_save(c, env_dict):
    return _env_crypt(c, json.dumps(env_dict or {})) if env_dict else ""
def bot_env_load(c, pr):
    try:
        raw = pr["env"] or ""
        if not raw: return {}
        return json.loads(_env_decrypt(c, raw))
    except Exception:
        return {}
def _env_decrypt(c, raw):
    key = _bot_env_key(c); data = base64.b64decode(raw); out = bytearray(); ctr = 0
    while len(out) < len(data):
        out += hashlib.sha256(key + ctr.to_bytes(4, "big")).digest(); ctr += 1
    return bytes(a ^ b for a, b in zip(data, out)).decode()
def parse_env_text(text):
    """KEY=VALUE line. Bhul hole (None, error)."""
    env = {}
    for line in str(text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"): continue
        if "=" not in line: return None, f"Env line ঠিক নেই: {line[:40]} — KEY=VALUE এভাবে দাও"
        k, v = line.split("=", 1); k = k.strip(); v = v.strip().strip('"').strip("'")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k):
            return None, f"Env নাম ঠিক নেই: {k[:40]}"
        if k.upper() in BOT_RESERVED_ENV:
            return None, f"{k} env দেওয়া যাবে না (server-এর নিজের)"
        if len(v) > 2000: return None, f"{k}-এর value অনেক বড়"
        env[k] = v
        if len(env) > 50: return None, "Env সর্বোচ্চ 50টা"
    return env, ""
def valid_bot_token(tok):
    return bool(re.fullmatch(r"\d{5,}:[A-Za-z0-9_-]{20,}", tok or ""))
def bot_entry_detect(paths):
    for cand in ("main.py", "bot.py", "app.py", "run.py", "index.py", "__main__.py"):
        if cand in paths: return cand
    root_py = sorted(p for p in paths if "/" not in p and p.lower().endswith(".py"))
    if root_py: return root_py[0]
    any_py = sorted(p for p in paths if p.lower().endswith(".py"))
    return any_py[0] if any_py else ""
def parse_bot_upload(payload):
    """ZIP/files payload -> ({path:bytes}, error)."""
    items = {}
    try:
        if payload.get("zip"):
            data = base64.b64decode(payload.get("data", ""), validate=True)
            if len(data) > 12 * 1024 * 1024: return None, "ZIP 12 MB-এর বেশি হবে না"
            zf = zipfile.ZipFile(io.BytesIO(data))
            infos = [i for i in zf.infolist() if not i.is_dir()]
            if len(infos) > 500: return None, "ZIP-এ 500 ফাইলের বেশি হবে না"
            tops = {i.filename.replace("\\", "/").strip("/").split("/")[0] for i in infos}
            strip_root = len(tops) == 1 and all("/" in i.filename.replace("\\", "/").strip("/") for i in infos)
            for info in infos:
                rel = info.filename.replace("\\", "/").strip("/")
                if strip_root: rel = rel.split("/", 1)[1]
                if rel.rsplit("/", 1)[-1] in (".env",) or "/__pycache__/" in "/" + rel:
                    continue
                rel = clean_rel_path(rel)
                if not rel: continue
                if file_ext(rel) and file_ext(rel) not in BOT_EXT and \
                   rel.rsplit("/", 1)[-1] not in ("requirements.txt", "Dockerfile", "Procfile", "LICENSE"):
                    continue
                if info.file_size > 10 * 1024 * 1024: return None, f"{rel} 10 MB-এর বেশি"
                items[rel] = zf.read(info)
        else:
            flist = payload.get("files") or []
            if not flist or len(flist) > 500: return None, "ফাইল সিলেক্ট করো (সর্বোচ্চ 500টা)"
            for fo in flist:
                rel = clean_rel_path(str(fo.get("path", "")).replace("\\", "/"))
                if not rel: return None, f"ফাইলের নাম ঠিক নেই: {fo.get('path','')}"
                if file_ext(rel) and file_ext(rel) not in BOT_EXT and \
                   rel.rsplit("/", 1)[-1] not in ("requirements.txt", "Dockerfile", "Procfile", "LICENSE"):
                    return None, f"এই ফাইল bot hosting-এ হবে না: {rel}"
                data = base64.b64decode(fo.get("data", ""), validate=True)
                if len(data) > 10 * 1024 * 1024: return None, f"{rel} 10 MB-এর বেশি"
                items[rel] = data
    except Exception:
        return None, "ZIP/ফাইল ঠিক নেই, আবার চেষ্টা করো"
    if not items: return None, "Bot-এর ফাইল পাওয়া যায়নি — Python (.py) ফাইল দাও"
    if sum(len(v) for v in items.values()) > 12 * 1024 * 1024:
        return None, "মোট 12 MB-এর বেশি হবে না"
    if not bot_entry_detect(list(items)):
        return None, "Python ফাইল (.py) পাওয়া যায়নি — main.py / bot.py দাও"
    return items, ""
def bot_dir(pid):
    assert re.fullmatch(r"[A-Za-z0-9]+", pid or "")
    return os.path.join(BOT_ROOT, pid)
def _bot_uid(user_id):
    # Prottek member alada uid: ekjoner bot onnojoner file/database porte parbe na.
    return 20000 + (int(user_id) % 40000)
def _bot_log_append(pid, text):
    try:
        os.makedirs(bot_dir(pid), exist_ok=True)
        with open(os.path.join(bot_dir(pid), "bot.log"), "a", errors="ignore") as fh:
            fh.write(text if text.endswith("\n") else text + "\n")
    except Exception:
        pass
def bot_log_tail(c, pr, lines=200):
    path = os.path.join(bot_dir(pr["id"]), "bot.log")
    try:
        with open(path, "rb") as fh:
            fh.seek(0, 2); size = fh.tell()
            fh.seek(max(0, size - 262144))
            text = fh.read().decode(errors="ignore")
    except Exception:
        return ""
    env = bot_env_load(c, pr)
    for v in env.values():
        if v and len(str(v)) >= 6: text = text.replace(str(v), "••••••")
    text = re.sub(r"\b\d{5,}:[A-Za-z0-9_-]{20,}\b", "••••••", text)
    return "\n".join(text.splitlines()[-lines:])
def _bot_limits():
    if resource is None: return
    try: resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
    except Exception: pass
    try: resource.setrlimit(resource.RLIMIT_FSIZE, (20 * 1024 * 1024, 20 * 1024 * 1024))
    except Exception: pass
    try: resource.setrlimit(resource.RLIMIT_NOFILE, (512, 512))
    except Exception: pass
    try: resource.setrlimit(resource.RLIMIT_NPROC, (128, 128))
    except Exception: pass
    try: resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except Exception: pass
def _bot_materialize(c, pr):
    """DB theke file bot folder-e bosay (.deps + log rekhe baki fresh)."""
    d = bot_dir(pr["id"]); os.makedirs(BOT_ROOT, exist_ok=True)
    # Bot-er alada uid jeno nijer folder-e dhukte pare (database 600, onner bot 700)
    for _d in (DATA, BOT_ROOT):
        try: os.chmod(_d, 0o755)
        except Exception: pass
    os.makedirs(d, exist_ok=True)
    for name in os.listdir(d):
        if name in (".deps", ".deps_hash", "bot.log"): continue
        path = os.path.join(d, name)
        if os.path.isdir(path) and not os.path.islink(path): shutil.rmtree(path, ignore_errors=True)
        else:
            try: os.remove(path)
            except Exception: pass
    rows = c.execute("SELECT path,content FROM bot_files WHERE project_id=?", (pr["id"],)).fetchall()
    for r in rows:
        rel = clean_rel_path(r["path"])
        if not rel: continue
        dest = os.path.join(d, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as fh: fh.write(bytes(r["content"] or b""))
    uid = _bot_uid(pr["user_id"])
    if os.geteuid() == 0:
        for root, dirs, files in os.walk(d):
            try: os.chown(root, uid, uid); os.chmod(root, 0o700)
            except Exception: pass
            for fn in files:
                fp = os.path.join(root, fn)
                try: os.chown(fp, uid, uid); os.chmod(fp, 0o600)
                except Exception: pass
    return d
def bot_start(pid, manual=False):
    """(ok, msg). Plan/ban/global check shoho."""
    with _bot_lock:
        ent = _bot_procs.get(pid)
        if ent and ent["proc"].poll() is None: return True, "Bot আগেই চলছে"
    c = db()
    pr = c.execute("""SELECT bp.*,u.banned,u.plan_id,u.plan_name,u.plan_until,u.plan_sites,
                      u.plan_cpanel,u.plan_storage_mb,u.plan_bot,u.plan_bot_limit,u.telegram_id owner_tg
                      FROM bot_projects bp JOIN users u ON u.id=bp.user_id WHERE bp.id=?""",
                   (pid,)).fetchone()
    if not pr: c.close(); return False, "Bot পাওয়া যায়নি"
    owner = {k: pr[k] for k in ("plan_id","plan_name","plan_until","plan_sites","plan_cpanel",
                                "plan_storage_mb","plan_bot","plan_bot_limit")}
    owner["telegram_id"] = pr["owner_tg"]; owner["id"] = pr["user_id"]
    if pr["banned"] and not is_admin(owner):
        c.execute("UPDATE bot_projects SET status='stopped',desired=0,last_error=? WHERE id=?",
                  ("আইডি ব্যান", pid)); c.commit(); c.close()
        return False, "আইডি ব্যান করা হয়েছে"
    try: bot_enabled = bool(pr["enabled"])
    except Exception: bot_enabled = True
    if not bot_enabled:
        c.execute("UPDATE bot_projects SET status='stopped',desired=0,last_error=? WHERE id=?",
                  ("Bot OFF করা আছে — ON করলেই চলবে", pid)); c.commit(); c.close()
        return False, "Bot OFF করা আছে — ON করলেই চলবে"
    if not bot_access(c, owner):
        c.execute("UPDATE bot_projects SET status='stopped',last_error=? WHERE id=?",
                  ("Plan-এ Bot Hosting নেই / মেয়াদ শেষ", pid)); c.commit(); c.close()
        return False, "Plan-এ Bot Hosting নেই — Bot Hosting-ওয়ালা plan কিনো"
    paths = [r["path"] for r in c.execute("SELECT path FROM bot_files WHERE project_id=?", (pid,))]
    entry = pr["entry"] if pr["entry"] in paths else bot_entry_detect(paths)
    if not entry:
        c.execute("UPDATE bot_projects SET status='error',desired=0,last_error=? WHERE id=?",
                  ("Python ফাইল (.py) নেই", pid)); c.commit(); c.close()
        return False, "Python ফাইল (.py) নেই — main.py আপলোড করো"
    env_user = bot_env_load(c, pr)
    d = _bot_materialize(c, pr)
    uid = _bot_uid(pr["user_id"]); as_user = uid if os.geteuid() == 0 else None
    # requirements.txt thakle package install (.deps folder-e, hash bodlalei abar)
    req = os.path.join(d, "requirements.txt")
    req_lines = []
    if os.path.isfile(req):
        try:
            req_lines = [ln.strip() for ln in open(req, errors="ignore")
                         if ln.strip() and not ln.strip().startswith("#")]
        except Exception:
            req_lines = []
    if req_lines:
        req_hash = hashlib.sha256(open(req, "rb").read()).hexdigest()
        hash_file = os.path.join(d, ".deps_hash")
        old_hash = open(hash_file).read().strip() if os.path.isfile(hash_file) else ""
        if req_hash != old_hash:
            _bot_log_append(pid, "[hosting] requirements.txt package install হচ্ছে...")
            pip_env = {"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
                       "HOME": d, "PIP_NO_CACHE_DIR": "1", "PYTHONUNBUFFERED": "1"}
            for _k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "no_proxy", "NO_PROXY"):
                if os.environ.get(_k): pip_env[_k] = os.environ[_k]
            try:
                r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-cache-dir",
                                    "--disable-pip-version-check", "--target", os.path.join(d, ".deps"),
                                    "-r", req],
                                   cwd=d, env=pip_env, timeout=180, capture_output=True, text=True,
                                   user=as_user, group=as_user)
                if r.returncode != 0:
                    tail = "\n".join((r.stdout + r.stderr).splitlines()[-15:])
                    _bot_log_append(pid, "[hosting] package install fail:\n" + tail)
                    c.execute("UPDATE bot_projects SET status='error',desired=0,last_error=? WHERE id=?",
                              ("requirements.txt package install হয়নি — log দেখো", pid))
                    c.commit(); c.close()
                    return False, "requirements.txt package install হয়নি — log দেখো"
                with open(hash_file, "w") as fh: fh.write(req_hash)
                if os.geteuid() == 0:
                    try: os.chown(hash_file, uid, uid)
                    except Exception: pass
                _bot_log_append(pid, "[hosting] package install হয়ে গেছে")
            except Exception as e:
                _bot_log_append(pid, f"[hosting] package install fail: {e}")
                c.execute("UPDATE bot_projects SET status='error',desired=0,last_error=? WHERE id=?",
                          ("requirements.txt package install হয়নি — log দেখো", pid))
                c.commit(); c.close()
                return False, "requirements.txt package install হয়নি — log দেখো"
    env = {"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"), "HOME": d,
           "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1",
           "PYTHONPATH": os.path.join(d, ".deps") + os.pathsep + d,
           "LANG": "C.UTF-8", "TZ": "Asia/Dhaka", "BOT_HOSTING": "1"}
    for k, v in (env_user or {}).items():
        if k.upper() not in BOT_RESERVED_ENV: env[k] = str(v)
    log_fh = open(os.path.join(d, "bot.log"), "ab")
    if os.geteuid() == 0:
        try: os.chown(os.path.join(d, "bot.log"), uid, uid)
        except Exception: pass
    _bot_log_append(pid, f"[hosting] Bot start হচ্ছে: python {entry}")
    try:
        proc = subprocess.Popen([sys.executable, "-u", entry], cwd=d, env=env,
                                stdin=subprocess.DEVNULL, stdout=log_fh, stderr=subprocess.STDOUT,
                                start_new_session=True, user=as_user, group=as_user,
                                preexec_fn=_bot_limits if resource else None)
    except Exception as e:
        log_fh.close()
        _bot_log_append(pid, f"[hosting] Bot start হয়নি: {e}")
        c.execute("UPDATE bot_projects SET status='error',desired=0,last_error=? WHERE id=?",
                  (f"Bot start হয়নি: {e}"[:200], pid)); c.commit(); c.close()
        return False, "Bot start হয়নি — log দেখো"
    log_fh.close()
    with _bot_lock:
        old = _bot_procs.get(pid, {})
        _bot_procs[pid] = {"proc": proc, "started": time.time(),
                           "restarts": [] if manual else old.get("restarts", [])}
    c.execute("""UPDATE bot_projects SET status='running',desired=1,pid=?,entry=?,
                 last_error='',started_at=?,updated=? WHERE id=?""",
              (proc.pid, entry, int(time.time()), int(time.time()), pid))
    c.commit(); c.close()
    return True, "Bot চালু হয়েছে"
def bot_stop(pid, keep_desired=False, reason=""):
    with _bot_lock:
        ent = _bot_procs.pop(pid, None)
    if ent and ent["proc"].poll() is None:
        try: os.killpg(os.getpgid(ent["proc"].pid), signal.SIGTERM)
        except Exception:
            try: ent["proc"].terminate()
            except Exception: pass
        try: ent["proc"].wait(timeout=5)
        except Exception:
            try: os.killpg(os.getpgid(ent["proc"].pid), signal.SIGKILL)
            except Exception:
                try: ent["proc"].kill()
                except Exception: pass
            try: ent["proc"].wait(timeout=3)
            except Exception: pass
    _bot_log_append(pid, "[hosting] Bot বন্ধ করা হয়েছে" + (f" ({reason})" if reason else ""))
    c = db()
    if keep_desired:
        c.execute("UPDATE bot_projects SET status='stopped',pid=0,last_error=?,updated=? WHERE id=?",
                  (reason, int(time.time()), pid))
    else:
        c.execute("UPDATE bot_projects SET status='stopped',desired=0,pid=0,last_error=?,updated=? WHERE id=?",
                  (reason, int(time.time()), pid))
    c.commit(); c.close()
    return True, "Bot বন্ধ হয়েছে"
def bot_delete(pid):
    bot_stop(pid)
    c = db()
    c.execute("DELETE FROM bot_files WHERE project_id=?", (pid,))
    c.execute("DELETE FROM bot_projects WHERE id=?", (pid,))
    c.commit(); c.close()
    shutil.rmtree(bot_dir(pid), ignore_errors=True)
def bot_monitor():
    """Crash hole auto-restart (ghontay 5 bar), plan meyad/ban hole auto stop,
    server restart hole desired bot abar chalu."""
    time.sleep(2)
    while True:
        try:
            c = db()
            rows = c.execute("""SELECT bp.*,u.banned,u.plan_id,u.plan_name,u.plan_until,u.plan_sites,
                                u.plan_cpanel,u.plan_storage_mb,u.plan_bot,u.plan_bot_limit,
                                u.telegram_id owner_tg
                                FROM bot_projects bp JOIN users u ON u.id=bp.user_id""").fetchall()
            c.close()
            for pr in rows:
                pid = pr["id"]
                owner = {k: pr[k] for k in ("plan_id","plan_name","plan_until","plan_sites",
                                            "plan_cpanel","plan_storage_mb","plan_bot","plan_bot_limit")}
                owner["telegram_id"] = pr["owner_tg"]; owner["id"] = pr["user_id"]
                c2 = db(); allowed = bot_access(c2, owner) and bool(pr["enabled"]) and not (pr["banned"] and not is_admin(owner)); c2.close()
                with _bot_lock:
                    ent = _bot_procs.get(pid)
                running = bool(ent and ent["proc"].poll() is None)
                if running and not allowed:
                    bot_stop(pid, keep_desired=True, reason="Plan-এ Bot Hosting নেই / মেয়াদ শেষ / ব্যান")
                    continue
                if ent and ent["proc"].poll() is not None:
                    code = ent["proc"].returncode
                    _bot_log_append(pid, f"[hosting] Bot বন্ধ হয়ে গেছে (exit code {code})")
                    with _bot_lock:
                        _bot_procs.pop(pid, None)
                    running = False
                    if pr["desired"] and allowed:
                        now = time.time()
                        recent = [t for t in ent.get("restarts", []) if now - t < 3600]
                        if len(recent) >= 5:
                            c3 = db()
                            c3.execute("""UPDATE bot_projects SET status='error',desired=0,pid=0,
                                          last_error=? WHERE id=?""",
                                       ("Bot বারবার crash করছে — log দেখে ঠিক করে আবার Start দাও", pid))
                            c3.commit(); c3.close()
                            _bot_log_append(pid, "[hosting] বারবার crash, auto-restart বন্ধ। Log দেখো।")
                            continue
                        if now - ent.get("started", 0) >= 10 or not recent:
                            with _bot_lock:
                                _bot_procs[pid] = {"proc": ent["proc"], "started": ent["started"],
                                                   "restarts": recent + [now]}
                            c3 = db()
                            c3.execute("UPDATE bot_projects SET restarts=restarts+1 WHERE id=?", (pid,))
                            c3.commit(); c3.close()
                            _bot_log_append(pid, "[hosting] Auto-restart হচ্ছে...")
                            bot_start(pid)
                            continue
                    else:
                        c3 = db()
                        c3.execute("""UPDATE bot_projects SET status=?,pid=0,last_error=? WHERE id=?""",
                                   ("error" if code else "stopped",
                                    f"Bot বন্ধ হয়ে গেছে (exit code {code}) — log দেখো" if code else "", pid))
                        c3.commit(); c3.close()
                        continue
                if pr["desired"] and allowed and not running:
                    # Crash-er por ontoto 10 second opekkha (rapid loop bondho)
                    last_r = max(ent.get("restarts", [0])) if ent else 0
                    if time.time() - last_r >= 10:
                        bot_start(pid)
                # log file boro hole tail rekhe chhoto koro
                try:
                    lp = os.path.join(bot_dir(pid), "bot.log")
                    if os.path.isfile(lp) and os.path.getsize(lp) > 512 * 1024:
                        with open(lp, "rb") as fh:
                            fh.seek(-131072, 2); tail = fh.read()
                        with open(lp, "wb") as fh: fh.write(tail)
                except Exception:
                    pass
        except Exception:
            pass
        time.sleep(5)



# ---------- PHP hosting: ZIP-e index.php thakle auto run, member+admin link ----------
_php_locks = {}
_php_locks_guard = threading.Lock()
def php_binary():
    for n in ("php-cgi", "php-cgi8.4", "php-cgi8.3", "php-cgi8.2", "php-cgi8.1", "php"):
        b = shutil.which(n)
        if b: return b
    return ""
def php_site_dir(pid):
    return os.path.join(DATA, "php_sites", re.sub(r"[^A-Za-z0-9]", "", pid))
def site_links(c, pid):
    """Jekono coding-ei automatic Member + Admin link (copyable).

    Member: /h/<id>/ (index na thakleo entry file serve_h khuje nebe).
    Admin: coding-e admin file/route thakle setai, na thakle /h/<id>/admin
    (serve_h sekhane admin entry page dekhabe, pore admin.php/html upload
    korle eki link-e setai khulbe)."""
    base = (PUBLIC_URL or "") + f"/h/{pid}/"
    paths = [r["path"] for r in c.execute(
        "SELECT path FROM cpanel_files WHERE project_id=? AND is_dir=0", (pid,))]
    low = {p.lower(): p for p in paths}
    # 1) Admin file thakle setai admin link (root age, tarpor nested)
    admin_names = ("admin.php", "admin.html", "admin.htm", "admin/index.php",
                   "admin/index.html", "admin/index.htm", "admin-panel.php",
                   "admin-panel.html", "adminpanel.php", "adminpanel.html",
                   "admin-login.php", "admin-login.html", "panel.php",
                   "panel.html", "dashboard.php", "dashboard.html",
                   "backend.php", "backend.html")
    for name in admin_names:
        if name in low:
            return base, base + quote(low[name])
    for name in admin_names:
        for p in paths:
            if p.lower().endswith("/" + name):
                return base, base + quote(p)
    # 2) Entry coding-e admin route thakle setai (?p=admin / #/admin jatiyo)
    for entry in ("index.php", "index.html", "index.htm", "app.php",
                  "app.html", "main.php", "main.html"):
        if entry not in low: continue
        row = c.execute("SELECT content FROM cpanel_files WHERE project_id=? AND path=? AND is_dir=0",
                        (pid, low[entry])).fetchone()
        if not row: continue
        code = bytes(row["content"] or b"").decode(errors="ignore")[:200000]
        m = re.search(r"[?&](p|page|view|route|tab|action)=admin\b", code, re.I)
        if m:
            return base, base + quote(low[entry]) + f"?{m.group(1)}=admin"
        if re.search(r"(?:href|location(?:\.href)?|hash)\s*=\s*[\"'][^\"']*#/admin\b", code, re.I) or \
           re.search(r"[\"']#/admin[\"']", code):
            return base, base + "#/admin"
        if entry.endswith(".php") and re.search(
                r"\$_(?:GET|REQUEST)\s*\[\s*[\"'](p|page|view|route|tab|action)[\"']\s*\][^;\n]{0,80}[\"']admin[\"']",
                code, re.I):
            m2 = re.search(r"\$_(?:GET|REQUEST)\s*\[\s*[\"'](p|page|view|route|tab|action)[\"']", code, re.I)
            return base, base + quote(low[entry]) + f"?{m2.group(1)}=admin"
    # 3) Coding-e admin nai: tobu automatic admin link
    return base, base + "admin"
def php_links(c, pid):
    return site_links(c, pid)
def php_materialize(c, pid):
    root = php_site_dir(pid)
    os.makedirs(root, exist_ok=True)
    for _d in (DATA, os.path.dirname(root), root):
        try: os.chmod(_d, 0o755)
        except Exception: pass
    manifest_path = os.path.join(root, ".deployx_manifest.json")
    try: old = json.load(open(manifest_path))
    except Exception: old = {}
    new = {}
    for r in c.execute("SELECT path,content FROM cpanel_files WHERE project_id=? AND is_dir=0", (pid,)):
        rel = clean_rel_path(r["path"])
        if not rel: continue
        data = bytes(r["content"] or b"")
        h = hashlib.sha256(data).hexdigest(); new[rel] = h
        dest = os.path.join(root, rel)
        if old.get(rel) != h or not os.path.isfile(dest):
            os.makedirs(os.path.dirname(dest) or root, exist_ok=True)
            with open(dest, "wb") as fh: fh.write(data)
    for rel in old:
        if rel not in new:
            try: os.remove(os.path.join(root, rel))
            except Exception: pass
    os.makedirs(os.path.join(root, ".sessions"), exist_ok=True)
    os.makedirs(os.path.join(root, "uploads"), exist_ok=True)
    with open(manifest_path, "w") as fh: json.dump(new, fh)
    if os.geteuid() == 0:
        for dp, dns, fns in os.walk(root):
            try: os.chown(dp, 65534, 65534); os.chmod(dp, 0o755)
            except Exception: pass
            for fn in fns:
                try: os.chown(os.path.join(dp, fn), 65534, 65534)
                except Exception: pass
    return root
# ---------- MySQL (MariaDB): PHP app-er database automatic ----------
# Onek PHP app (earning/panel script) config.php-te localhost MySQL dhore ney;
# database na thakle die() kore blank white page dey. Tai server-e MariaDB
# chole, site-er config theke db/user/pass pore automatic database+user
# toiri hoy, .sql dump thakle import-o hoy. Data volume-e thake.
MYSQL_SOCKET = "/tmp/deployx-mysql.sock"
_mysql_lock = threading.Lock()
_mysql_proc = [None]
_mysql_provisioned = {}
def _which_any(names):
    for n in names:
        b = shutil.which(n)
        if b: return b
    return ""
def mysql_client():
    return _which_any(("mariadb", "mysql"))
def _mysql_ping():
    admin = _which_any(("mariadb-admin", "mysqladmin"))
    if not admin: return False
    try:
        pr = subprocess.run([admin, f"--socket={MYSQL_SOCKET}", "-uroot", "ping"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5)
        return pr.returncode == 0
    except Exception:
        return False
def mysql_ensure():
    server_bin = _which_any(("mariadbd", "mysqld"))
    if not server_bin or not mysql_client(): return False
    with _mysql_lock:
        if _mysql_ping(): return True
        datadir = os.path.join(DATA, "mysql")
        os.makedirs(datadir, exist_ok=True)
        if not os.path.isdir(os.path.join(datadir, "mysql")):
            install = _which_any(("mariadb-install-db", "mysql_install_db"))
            if not install: return False
            try:
                subprocess.run([install, f"--datadir={datadir}", "--user=root",
                                "--auth-root-authentication-method=socket",
                                "--skip-test-db"],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
            except Exception as e:
                print("mysql install-db fail:", e); return False
        try:
            _mysql_proc[0] = subprocess.Popen(
                [server_bin, "--user=root", f"--datadir={datadir}",
                 f"--socket={MYSQL_SOCKET}", "--pid-file=/tmp/deployx-mysql.pid",
                 "--bind-address=127.0.0.1", "--port=3306", "--skip-name-resolve",
                 "--innodb-buffer-pool-size=64M", "--max-connections=60",
                 "--log-error=/tmp/deployx-mysql.log"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            print("mysql start fail:", e); return False
        for _ in range(60):
            if _mysql_ping(): return True
            time.sleep(0.5)
        print("mysql start timeout")
        return False
def _mysql_root(sql, timeout=30):
    client = mysql_client()
    if not client: return None
    try:
        pr = subprocess.run([client, f"--socket={MYSQL_SOCKET}", "-uroot", "-N", "-B"],
                            input=sql.encode(), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=timeout)
        if pr.returncode != 0:
            print("mysql sql fail:", pr.stderr.decode(errors="ignore")[:300])
            return None
        return pr.stdout.decode(errors="ignore")
    except Exception as e:
        print("mysql sql error:", e); return None
def _parse_db_creds(root):
    """Site-er PHP config theke db host/user/pass/name ber koro (literal hole)."""
    cand = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in (".sessions", "uploads", "vendor", "node_modules")]
        for fn in fns:
            if fn.lower().endswith(".php"):
                cand.append(os.path.join(dp, fn))
    def prio(p):
        b = os.path.basename(p).lower()
        return (0 if any(k in b for k in ("config", "db", "connection", "database", "settings", "env")) else 1,
                len(p))
    cand.sort(key=prio)
    host = user = pw = dbname = ""
    varmap = {"host": "host", "db_host": "host", "dbhost": "host", "hostname": "host",
              "server": "host", "db_server": "host", "servername": "host",
              "mysql_host": "host", "database_host": "host", "host_name": "host",
              "mysql_user": "user", "database_user": "user",
              "mysql_pass": "pw", "mysql_password": "pw", "database_pass": "pw",
              "database_password": "pw", "mysql_db": "dbname",
              "database_name": "dbname", "mysql_database": "dbname",
              "user": "user", "db_user": "user", "dbuser": "user", "username": "user",
              "db_username": "user",
              "pass": "pw", "password": "pw", "db_pass": "pw", "dbpass": "pw",
              "db_password": "pw", "passwd": "pw",
              "db": "dbname", "dbname": "dbname", "db_name": "dbname",
              "database": "dbname", "db_database": "dbname"}
    found = {}
    for path in cand[:250]:
        try:
            if os.path.getsize(path) > 512 * 1024: continue
            code = open(path, errors="ignore").read()
        except Exception:
            continue
        if "mysqli" not in code and "PDO" not in code and "DB_" not in code and \
           "db_" not in code.lower() and "database" not in code.lower():
            continue
        m = re.search(r"(?:mysqli_connect|new\s+mysqli)\s*\(\s*[\"']([^\"']*)[\"']\s*,\s*[\"']([^\"']*)[\"']"
                      r"\s*,\s*[\"']([^\"']*)[\"']\s*(?:,\s*[\"']([^\"']*)[\"'])?", code)
        if m and m.group(2):
            return {"host": m.group(1), "user": m.group(2), "pw": m.group(3),
                    "dbname": m.group(4) or ""}
        m = re.search(r"mysql:host=([^;\"']+)(?:;[^\"']*)?;dbname=([^;\"']+)(?:;[^\"']*)?[\"']\s*,\s*[\"']([^\"']*)[\"']"
                      r"\s*,\s*[\"']([^\"']*)[\"']", code)
        if m:
            return {"host": m.group(1), "dbname": m.group(2), "user": m.group(3), "pw": m.group(4)}
        for name, val in re.findall(r"define\s*\(\s*[\"'](DB_[A-Z_]+)[\"']\s*,\s*[\"']([^\"']*)[\"']", code):
            key = varmap.get(name.lower())
            if key and key not in found: found[key] = val
        for name, val in re.findall(r"\$([A-Za-z_][A-Za-z0-9_]*)\s*=\s*[\"']([^\"']*)[\"']\s*;", code):
            key = varmap.get(name.lower())
            if key and key not in found and val: found[key] = val
        if found.get("user") and found.get("dbname"):
            return {"host": found.get("host", "localhost"), "user": found["user"],
                    "pw": found.get("pw", ""), "dbname": found["dbname"]}
    if found.get("user") and found.get("dbname"):
        return {"host": found.get("host", "localhost"), "user": found["user"],
                "pw": found.get("pw", ""), "dbname": found["dbname"]}
    return None
def mysql_provision_site(pid, root):
    creds = _parse_db_creds(root)
    if not creds: return "no-creds"
    host = (creds.get("host") or "localhost").strip().lower()
    if host not in ("localhost", "127.0.0.1", "::1", ""):
        return "remote"  # remote database: app nijei connect korbe
    user, dbname, pw = creds["user"].strip(), creds["dbname"].strip(), creds.get("pw", "")
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", user or "") or \
       not re.fullmatch(r"[A-Za-z0-9_]{1,64}", dbname or ""):
        return "bad-names"
    cache_key = hashlib.sha256(f"{user}|{dbname}|{pw}".encode()).hexdigest()
    if _mysql_provisioned.get(pid) == cache_key and _mysql_ping():
        return "ok"
    if not mysql_ensure(): return "mysql-down"
    pw_sql = pw.replace("\\", "\\\\").replace("'", "\\'")
    sql = (f"CREATE DATABASE IF NOT EXISTS `{dbname}` CHARACTER SET utf8mb4;\n"
           f"CREATE USER IF NOT EXISTS '{user}'@'localhost' IDENTIFIED BY '{pw_sql}';\n"
           f"CREATE USER IF NOT EXISTS '{user}'@'127.0.0.1' IDENTIFIED BY '{pw_sql}';\n"
           f"ALTER USER '{user}'@'localhost' IDENTIFIED BY '{pw_sql}';\n"
           f"ALTER USER '{user}'@'127.0.0.1' IDENTIFIED BY '{pw_sql}';\n"
           f"GRANT ALL PRIVILEGES ON `{dbname}`.* TO '{user}'@'localhost';\n"
           f"GRANT ALL PRIVILEGES ON `{dbname}`.* TO '{user}'@'127.0.0.1';\n"
           "FLUSH PRIVILEGES;\n")
    if _mysql_root(sql) is None: return "sql-fail"
    # .sql dump thakle ar database faka thakle import
    out = _mysql_root(f"SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='{dbname}';")
    try: tables = int((out or "0").strip().splitlines()[0])
    except Exception: tables = -1
    if True:
        sql_files = []
        for dp, dns, fns in os.walk(root):
            dns[:] = [d for d in dns if d not in (".sessions", "uploads", "vendor")]
            for fn in fns:
                if fn.lower().endswith(".sql"):
                    sql_files.append(os.path.join(dp, fn))
        sql_files.sort(key=lambda p: (0 if any(k in os.path.basename(p).lower()
                        for k in ("database", "db", "install", "backup")) else 1, len(p)))
        marker_path = os.path.join(root, ".deployx_sql_imported.json")
        try: imported = json.load(open(marker_path))
        except Exception: imported = []
        for sf in sql_files[:3]:
            try:
                if os.path.getsize(sf) > 30 * 1024 * 1024: continue
                sf_hash = hashlib.sha256(open(sf, "rb").read()).hexdigest()
                if sf_hash in imported: continue
                with open(sf, "rb") as fh:
                    pr = subprocess.run([mysql_client(), f"--socket={MYSQL_SOCKET}",
                                         f"-u{user}", f"-p{pw}", dbname],
                                        stdin=fh, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, timeout=60)
                print("mysql import", pid, os.path.basename(sf), pr.returncode)
                if pr.returncode == 0:
                    imported.append(sf_hash)
                    try: json.dump(imported, open(marker_path, "w"))
                    except Exception: pass
                    break
            except Exception as e:
                print("mysql import fail:", e)
        # .sql nai: PHP coding-er bhitore CREATE TABLE thakle segulo chaliye
        # table baniye dao (install/upgrade file-er INSERT default shoho).
        out = _mysql_root(f"SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='{dbname}';")
        try: tables = int((out or "0").strip().splitlines()[0])
        except Exception: tables = -1
        if tables == 0:
            creates, inserts = [], []
            for dp, dns, fns in os.walk(root):
                dns[:] = [d for d in dns if d not in (".sessions", "uploads", "vendor", "node_modules")]
                for fn in fns:
                    if not fn.lower().endswith(".php"): continue
                    fp = os.path.join(dp, fn)
                    try:
                        if os.path.getsize(fp) > 1024 * 1024: continue
                        code = open(fp, errors="ignore").read()
                    except Exception:
                        continue
                    for m in re.finditer(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?`?[A-Za-z0-9_]+`?\s*\(.*?\)\s*(?:ENGINE\s*=\s*\w+[^;\"']*)?;",
                                         code, re.I | re.S):
                        stmt = m.group(0)
                        if "$" not in stmt and len(stmt) < 20000:
                            stmt = re.sub(r"CREATE\s+TABLE\s+(?!IF\s+NOT\s+EXISTS)",
                                          "CREATE TABLE IF NOT EXISTS ", stmt, flags=re.I)
                            creates.append(stmt)
                    if any(k in fn.lower() for k in ("install", "setup", "upgrade", "schema", "migrate", "seed")):
                        for m in re.finditer(r"INSERT\s+(?:IGNORE\s+)?INTO\s+`?[A-Za-z0-9_]+`?\s*(?:\([^)]*\))?\s*VALUES\s*\(.*?\)\s*;",
                                             code, re.I | re.S):
                            stmt = m.group(0)
                            if "$" not in stmt and len(stmt) < 20000:
                                inserts.append(re.sub(r"INSERT\s+(?!IGNORE)", "INSERT IGNORE ",
                                                      stmt, flags=re.I))
            seen = set(); uniq_creates = []
            for stmt in creates:
                key = re.search(r"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+`?([A-Za-z0-9_]+)", stmt, re.I)
                name = key.group(1).lower() if key else stmt[:60]
                if name not in seen:
                    seen.add(name); uniq_creates.append(stmt)
            done = 0
            for stmt in uniq_creates[:200]:
                if _mysql_root(f"USE `{dbname}`;\n{stmt}") is not None: done += 1
            for stmt in inserts[:200]:
                _mysql_root(f"USE `{dbname}`;\n{stmt}")
            if done: print("mysql create-table from php", pid, done)
            out = _mysql_root(f"SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='{dbname}';")
            try: tables = int((out or "0").strip().splitlines()[0])
            except Exception: tables = -1
            if tables == 0:
                # Coding-e table bananor SQL-o nai (.sql upload hoyni):
                # query theke table/column name bujhe generic schema baniye dao,
                # jate site ontoto khule; asol data thakle .sql import-ei asbe.
                tbl_cols = {}
                def add_col(t, col):
                    t, col = t.lower(), col.lower()
                    if t in ("select", "where", "dual", "information_schema") or \
                       col in ("id", "select", "from", "where", "and", "or", "order", "limit"):
                        return
                    if re.fullmatch(r"[a-z0-9_]{1,64}", t) and re.fullmatch(r"[a-z0-9_]{1,64}", col):
                        tbl_cols.setdefault(t, set()).add(col)
                for dp, dns, fns in os.walk(root):
                    dns[:] = [d for d in dns if d not in (".sessions", "uploads", "vendor", "node_modules")]
                    for fn in fns:
                        if not fn.lower().endswith(".php"): continue
                        fp = os.path.join(dp, fn)
                        try:
                            if os.path.getsize(fp) > 1024 * 1024: continue
                            code = open(fp, errors="ignore").read()
                        except Exception:
                            continue
                        for m in re.finditer(r"(?:FROM|JOIN|INTO|UPDATE)\s+`?([A-Za-z0-9_]+)`?", code, re.I):
                            tbl_cols.setdefault(m.group(1).lower(), set())
                        for m in re.finditer(r"INSERT\s+(?:IGNORE\s+)?INTO\s+`?([A-Za-z0-9_]+)`?\s*\(([^)]*)\)", code, re.I):
                            for col in m.group(2).split(","):
                                add_col(m.group(1), col.strip().strip("`"))
                        for m in re.finditer(r"UPDATE\s+`?([A-Za-z0-9_]+)`?\s+SET\s+(.+?)(?:WHERE|;|[\"'])", code, re.I | re.S):
                            for col in re.findall(r"`?([A-Za-z0-9_]+)`?\s*=", m.group(2)):
                                add_col(m.group(1), col)
                        for m in re.finditer(r"SELECT\s+(.+?)\s+FROM\s+`?([A-Za-z0-9_]+)`?", code, re.I | re.S):
                            cols_part = m.group(1)
                            if "*" not in cols_part and "(" not in cols_part:
                                for col in cols_part.split(","):
                                    col = col.strip().split(".")[-1].strip().strip("`").split()[0] if col.strip() else ""
                                    add_col(m.group(2), col)
                tbl_cols = {t: cols for t, cols in tbl_cols.items()
                            if re.fullmatch(r"[a-z0-9_]{1,64}", t) and
                            t not in ("select", "where", "dual")}
                made = 0
                for t, cols in list(tbl_cols.items())[:80]:
                    col_defs = ["`id` INT AUTO_INCREMENT PRIMARY KEY"]
                    for col in sorted(cols)[:120]:
                        if col == "id": continue
                        if col.endswith(("_id", "_count", "_views")) or col in (
                                "views", "status", "is_admin", "is_active", "active",
                                "enabled", "banned", "verified", "level", "points"):
                            col_defs.append(f"`{col}` INT DEFAULT 0")
                        elif any(k in col for k in ("amount", "balance", "price", "money",
                                                    "bonus", "commission", "rate", "fee")):
                            col_defs.append(f"`{col}` DECIMAL(14,2) DEFAULT 0")
                        elif any(k in col for k in ("description", "message", "content",
                                                    "notice", "details", "body", "text")):
                            col_defs.append(f"`{col}` TEXT")
                        elif any(k in col for k in ("created", "updated", "date", "time")):
                            col_defs.append(f"`{col}` VARCHAR(64) DEFAULT ''")
                        else:
                            col_defs.append(f"`{col}` VARCHAR(255) DEFAULT ''")
                    if _mysql_root(f"USE `{dbname}`;\nCREATE TABLE IF NOT EXISTS `{t}` "
                                   f"({', '.join(col_defs)}) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;") is not None:
                        made += 1
                if made:
                    print("mysql auto-schema", pid, made, "tables")
                    # settings jatiyo table-e ekta default row, na hole site_name
                    # faka peye onek app die kore.
                    for t in ("settings", "site_settings", "config", "general_settings", "options"):
                        if t in tbl_cols:
                            cols = tbl_cols[t]
                            vals = {}
                            for col in cols:
                                if col in ("site_name", "title", "name", "site_title"):
                                    vals[col] = "My Site"
                                elif col in ("admin_user", "admin_username", "username"):
                                    vals[col] = "admin"
                                elif col in ("admin_pass", "admin_password", "password"):
                                    vals[col] = hashlib.md5(b"admin123").hexdigest()
                                elif col in ("currency",):
                                    vals[col] = "BDT"
                                elif col in ("maintenance", "maintenance_mode"):
                                    vals[col] = "0"
                            if vals:
                                col_sql = ",".join(f"`{k}`" for k in vals)
                                val_sql = ",".join("'" + v.replace("'", "\\'") + "'" for v in vals.values())
                                _mysql_root(f"USE `{dbname}`;\nINSERT IGNORE INTO `{t}` (id,{col_sql}) "
                                            f"VALUES (1,{val_sql});")
                    out = _mysql_root(f"SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='{dbname}';")
                    try: tables = int((out or "0").strip().splitlines()[0])
                    except Exception: tables = -1
    _mysql_provisioned[pid] = cache_key
    print("mysql provisioned", pid, dbname, "tables", tables)
    return "ok" if tables > 0 else "ok-empty-db"

_server_addr_cache = [""]
def server_addr():
    if _server_addr_cache[0]: return _server_addr_cache[0]
    host = urlparse(PUBLIC_URL).hostname or ""
    try:
        import socket
        _server_addr_cache[0] = socket.gethostbyname(host) if host else "127.0.0.1"
    except Exception:
        _server_addr_cache[0] = "127.0.0.1"
    return _server_addr_cache[0]
def php_run(c, pid, script_rel, method, query, headers, body, request_uri,
            client_ip="", host=""):
    binary = php_binary()
    if not binary: return 503, [("Content-Type", "text/html; charset=utf-8")], "PHP server ekhono ready na, ektu pore try koro।".encode()
    with _php_locks_guard:
        lock = _php_locks.setdefault(pid, threading.Lock())
    with lock:
        root = php_materialize(c, pid)
        db_status = ""
        try: db_status = mysql_provision_site(pid, root) or ""
        except Exception as e: print("mysql provision error:", e)
        script = os.path.join(root, script_rel)
        https = PUBLIC_URL.startswith("https://")
        server_name = urlparse(PUBLIC_URL).netloc or host or "localhost"
        # cPanel/Apache-r moto purno $_SERVER: HTTP_HOST / SERVER_ADDR na thakle
        # onek PHP app domain/license check-e atke blank white page dey (die()).
        env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": root, "TMPDIR": "/tmp",
               "REQUEST_METHOD": method, "SCRIPT_FILENAME": script,
               "SCRIPT_NAME": f"/h/{pid}/{script_rel}", "PHP_SELF": f"/h/{pid}/{script_rel}",
               "REQUEST_URI": request_uri, "QUERY_STRING": query,
               "DOCUMENT_ROOT": root, "SERVER_NAME": server_name,
               "HTTP_HOST": host or server_name,
               "SERVER_ADDR": server_addr(), "SERVER_PORT": "443" if https else "80",
               "REMOTE_ADDR": client_ip or "127.0.0.1", "REMOTE_PORT": "0",
               "SERVER_SOFTWARE": "Apache", "SERVER_PROTOCOL": "HTTP/1.1",
               "REQUEST_SCHEME": "https" if https else "http",
               "DOCUMENT_URI": f"/h/{pid}/{script_rel}", "PATH_INFO": "",
               "GATEWAY_INTERFACE": "CGI/1.1",
               "REDIRECT_STATUS": "200", "HTTPS": "on" if https else ""}
        for k, v in headers.items():
            key = k.upper().replace("-", "_")
            if key == "CONTENT_TYPE": env["CONTENT_TYPE"] = v
            elif key == "CONTENT_LENGTH": env["CONTENT_LENGTH"] = v
            else: env["HTTP_" + key] = v
        env.setdefault("CONTENT_LENGTH", str(len(body or b"")))
        def drop():
            if os.geteuid() == 0:
                os.setgroups([]); os.setgid(65534); os.setuid(65534)
            if resource:
                resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
                resource.setrlimit(resource.RLIMIT_FSIZE, (25*1024*1024, 25*1024*1024))
        cmd = [binary, "-d", f"open_basedir={root}:/tmp",
               "-d", "disable_functions=exec,shell_exec,system,passthru,popen,proc_open,proc_close,pcntl_exec",
               "-d", "display_errors=0", "-d", "log_errors=1", "-d", "expose_php=0",
               "-d", f"session.save_path={root}/.sessions",
               "-d", f"session.cookie_path=/h/{pid}/",
               "-d", f"mysqli.default_socket={MYSQL_SOCKET}",
               "-d", f"pdo_mysql.default_socket={MYSQL_SOCKET}",
               "-d", "upload_max_filesize=10M", "-d", "post_max_size=12M",
               "-d", "memory_limit=128M", "-d", "max_execution_time=25"]
        if "cgi" not in os.path.basename(binary): cmd.append(script)
        try:
            pr = subprocess.run(cmd, input=body or b"", stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, cwd=os.path.dirname(script) or root,
                                env=env, timeout=35, preexec_fn=drop)
            out = pr.stdout or b""
            php_stderr = (pr.stderr or b"").decode(errors="ignore")
        except subprocess.TimeoutExpired:
            return 504, [("Content-Type", "text/html; charset=utf-8")], "PHP site timeout — abar try koro।".encode()
        except Exception:
            return 500, [("Content-Type", "text/html; charset=utf-8")], "PHP site run hoyni — abar try koro।".encode()
    # CGI header alada koro
    head, sep, payload = out.partition(b"\r\n\r\n")
    if not sep: head, sep, payload = out.partition(b"\n\n")
    if not sep: return 200, [("Content-Type", "text/html; charset=utf-8")], out
    status, hdrs = 200, []
    for line in head.decode(errors="ignore").splitlines():
        if ":" not in line: continue
        k, v = line.split(":", 1); k, v = k.strip(), v.strip()
        if k.lower() == "status":
            try: status = int(v.split()[0])
            except Exception: pass
        elif k.lower() not in ("content-length", "x-content-type-options",
                               "content-security-policy", "strict-transport-security"):
            hdrs.append((k, v))
    if not any(k.lower() == "content-type" for k, _ in hdrs):
        hdrs.append(("Content-Type", "text/html; charset=utf-8"))
    # Blank white page na: PHP fatal/parse error hole karon shoho page dekhabe,
    # jate site owner bujhte pare (DB nai / extension nai / coding vul).
    if not payload.strip() and status == 200 and method == "GET":
        fatal = ""
        warn_lines = []
        for line in php_stderr.splitlines():
            if re.search(r"(Fatal error|Parse error|Uncaught)", line) and not fatal:
                fatal = line.strip()
            elif re.search(r"(Warning|Deprecated|Notice)", line) and len(warn_lines) < 3:
                warn_lines.append(line.strip())
        entry_like = os.path.basename(script_rel).lower() in (
            "index.php", "login.php", "register.php", "dashboard.php",
            "home.php", "main.php", "app.php")
        if fatal or entry_like:
            detail = ""
            for raw_line in ([fatal] if fatal else []) + warn_lines:
                safe = re.sub(r"/data/php_sites/[^/\s]+/", "", raw_line)
                safe = re.sub(r"Stack trace:.*", "", safe).strip()
                if safe:
                    detail += (f"<p style='word-break:break-word;color:#b91c1c'>"
                               f"<b>{htmlmod.escape(safe[:400])}</b></p>")
            db_hint = {
                "no-creds": "তোমার coding-এ database config খুঁজে পাওয়া যায়নি — config ফাইলে DB host/user/password/name ঠিকমতো আছে কিনা দেখো।",
                "remote": "তোমার coding অন্য server-এর database ব্যবহার করছে — ওই database server চালু/allow আছে কিনা দেখো।",
                "ok-empty-db": "Database তৈরি হয়েছে কিন্তু ভিতরে কোনো table নেই — coding-এর সাথে .sql ফাইলটা upload করো, অথবা install page থাকলে সেটা খোলো।",
                "ok": "Database connect হওয়ার কথা — তবু coding থেমে গেছে, config/settings check করো।",
                "mysql-down": "Database server চালু হয়নি — একটু পরে আবার চেষ্টা করো।",
                "sql-fail": "Database তৈরি করা যায়নি — config-এর DB user/name check করো।",
                "bad-names": "Config-এর DB user/name-এ অদ্ভুত অক্ষর আছে — শুধু ইংরেজি অক্ষর, সংখ্যা আর _ ব্যবহার করো।",
            }.get(db_status, "")
            if db_hint:
                detail += f"<p style='color:#5b6b8c;line-height:1.6'>{htmlmod.escape(db_hint)}</p>"
            page_html = ("<!doctype html><html lang=bn><head><meta charset=utf-8>"
                "<meta name=viewport content='width=device-width,initial-scale=1'>"
                "<title>Site Error</title></head>"
                "<body style='font-family:system-ui,sans-serif;margin:0;background:#f4f7ff;color:#12244d;"
                "display:grid;place-items:center;min-height:100vh;padding:18px;box-sizing:border-box'>"
                "<div style='background:#fff;border:1px solid #e3ebff;border-radius:20px;padding:26px;"
                "max-width:520px;width:100%;box-shadow:0 8px 28px rgba(20,50,120,.1)'>"
                "<h1 style='font-size:21px;margin:0 0 10px'>সাইট চালু হয়নি</h1>"
                "<p style='color:#5b6b8c;line-height:1.6'>তোমার PHP coding কোনো output না দিয়ে থেমে গেছে। "
                "সাধারণ কারণ: database (MySQL) connect হয়নি, config-এ ভুল তথ্য, অথবা coding-এ error।</p>"
                + detail +
                "<p style='color:#5b6b8c;line-height:1.6'>cPanel File Manager-এ config ফাইলটা check করো — "
                "database host/user/password ঠিক আছে কিনা।</p>"
                "</div></body></html>")
            return 500, [("Content-Type", "text/html; charset=utf-8")], page_html.encode()
    return status, hdrs, payload

def profit_stats(c):
    # Dhaka din (UTC+6): ajker shuru
    now = int(time.time()); day = (now + 6*3600) // 86400 * 86400 - 6*3600
    q = lambda sql, a=(): float(c.execute(sql, a).fetchone()[0] or 0)
    today_sale = q("SELECT COALESCE(SUM(price),0) FROM plan_sales WHERE created>=?", (day,))
    today_n = int(c.execute("SELECT COUNT(*) FROM plan_sales WHERE created>=? AND price>0", (day,)).fetchone()[0])
    today_ref = q("SELECT COALESCE(SUM(amount),0) FROM refer_earnings WHERE created>=?", (day,))
    today_gift = q("SELECT COALESCE(SUM(amount),0) FROM gift_redemptions WHERE created>=?", (day,))
    today_dep = q("SELECT COALESCE(SUM(amount),0) FROM deposits WHERE credited=1 AND created>=?", (day,))
    life_sale = q("SELECT COALESCE(SUM(price),0) FROM plan_sales")
    life_ref = q("SELECT COALESCE(SUM(amount),0) FROM refer_earnings")
    life_gift = q("SELECT COALESCE(SUM(amount),0) FROM gift_redemptions")
    return {"today_sale": today_sale, "today_n": today_n, "today_ref": today_ref,
            "today_gift": today_gift, "today_dep": today_dep,
            "today_profit": today_sale - today_ref - today_gift,
            "life_sale": life_sale, "life_ref": life_ref, "life_gift": life_gift,
            "life_profit": life_sale - life_ref - life_gift}

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "Server"; sys_version = ""
    _csp = ("default-src 'self'; script-src 'self' 'unsafe-inline' https://telegram.org; "
            "style-src 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
            "img-src 'self' data: blob: https:; connect-src 'self'; frame-ancestors 'self' https://web.telegram.org "
            f"https://telegram.org https://*.telegram.org; base-uri 'self'; form-action 'self' {QUICKPAY_URL}")
    def log_message(self, *a): pass
    def end_headers(self):
        self.send_header("Content-Security-Policy", self._csp)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if not getattr(self, "_cache_ok", False):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()
    def client_ip(self):
        xff = self.headers.get("X-Forwarded-For", "")
        return (xff.split(",")[0].strip() if xff else self.client_address[0]) or "?"
    def rate_ok(self, bucket, limit, window=60):
        now = time.time(); key = (bucket, self.client_ip())
        hits = [t for t in _rate.get(key, []) if now - t < window]
        if len(hits) >= limit: _rate[key] = hits; return False
        hits.append(now); _rate[key] = hits; return True
    def cookie_token(self):
        for part in self.headers.get("Cookie", "").split(";"):
            if part.strip().startswith("token="): return part.strip()[6:]
        return ""
    def _gz(self, b):
        if len(b) > 800 and "gzip" in self.headers.get("Accept-Encoding", ""):
            return gzip.compress(b, 6), True
        return b, False
    def send_html(self, html, code=200):
        b, gz = self._gz(html.encode()); self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        if gz: self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("X-Content-Type-Options", "nosniff"); self.end_headers(); self.wfile.write(b)
    def send_bytes(self, b, ctype, cache=86400, download_name=""):
        self._cache_ok = True
        self.send_response(200); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        if download_name:
            self.send_header("Content-Disposition",
                             f'attachment; filename="{re.sub(r"[^A-Za-z0-9._-]", "_", download_name)}"')
        self.send_header("Cache-Control", f"public, max-age={cache}"); self.end_headers(); self.wfile.write(b)
    def send_json(self, obj, code=200, cors=False):
        b = json.dumps(obj, ensure_ascii=False).encode(); self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if cors: self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def user(self):
        tok = self.cookie_token()
        if not tok: return None
        th = hashlib.sha256(tok.encode()).hexdigest()
        c = db()
        r = c.execute("""SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id
                         WHERE s.token=? AND s.created>?""", (th, int(time.time()) - SESSION_TTL)).fetchone()
        if not r:  # purono (hash chara) session thakle ekbar migrate
            r = c.execute("""SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id
                             WHERE s.token=? AND s.created>?""", (tok, int(time.time()) - SESSION_TTL)).fetchone()
            if r:
                c.execute("UPDATE sessions SET token=? WHERE token=?", (th, tok)); c.commit()
        c.close(); return r
    def raw_body(self):
        try: n = int(self.headers.get("Content-Length", 0))
        except Exception: n = 0
        if n > 16 * 1024 * 1024: return b"__TOO_BIG__"
        return self.rfile.read(n) if n else b""
    def form(self, raw=None):
        return {k: v[0] for k, v in parse_qs((raw if raw is not None else self.raw_body()).decode(errors="ignore")).items()}
    def redirect(self, to, cookie=None):
        self.send_response(302); self.send_header("Location", to)
        if cookie: self.send_header("Set-Cookie", cookie)
        self.end_headers()
    def need_login(self, c):
        # Chrome-e panel-er coding jabe na: shudhu block/loader page.
        return self.send_html(gate_html(c))

    def join_gate(self, c, u, missing):
        rows = ""
        for ch in missing:
            link = ch["link"] or ("https://t.me/" + str(ch["chat_id"]).lstrip("@"))
            rows += f"""<div class=joinrow><div class="ic i2">{icon("megaphone",20)}</div>
            <div style="flex:1"><b>{esc(ch['name'])}</b><div class=small>Channel-এ join করো</div></div>
            <a class="btn btn2" href="{esc(link)}" target=_blank>{icon("send",16)}Join</a></div>"""
        body = f"""<div class=card style="text-align:center;padding:26px 18px">
        <div class=logo style="margin:auto;width:64px;height:64px">{icon("megaphone",30)}</div>
        <h2>আগে Channel Join করো</h2>
        <p class=small>নিচের channel গুলোতে join না করলে panel ব্যবহার করা যাবে না।<br>Join করে এসে আবার চেক করো।</p></div>
        {rows}
        <a class="btn bigbtn btn3" href="/?recheck=1">{icon("check",18)} Join করেছি, আবার চেক করো</a>"""
        return self.send_html(page(c, "Channel Join", body, u, "home"))


    def send_raw(self, code, hdrs, body):
        self._csp = ("sandbox allow-scripts allow-forms allow-popups allow-modals allow-downloads; "
                     "default-src * data: blob: 'unsafe-inline' 'unsafe-eval'; frame-ancestors *")
        self.send_response(code)
        for k, v in hdrs: self.send_header(k, v)
        self.send_header("Content-Length", str(len(body))); self.end_headers()
        if self.command != "HEAD": self.wfile.write(body)
    def serve_h(self, c, p, q, raw=b""):
        rest = p[3:].strip("/")
        pid, _, fpath = rest.partition("/")
        if pid and p == f"/h/{pid}":
            return self.redirect(f"/h/{pid}/" + (("?" + urlparse(self.path).query) if urlparse(self.path).query else ""))
        proj = c.execute("""SELECT pr.*,u.banned,u.plan_id,u.plan_name,u.plan_until,u.plan_sites,
                            u.plan_cpanel,u.plan_storage_mb,u.telegram_id owner_tg
                            FROM cpanel_projects pr JOIN users u ON u.id=pr.user_id
                            WHERE pr.id=? AND pr.enabled=1""", (pid,)).fetchone()
        if not proj or proj["banned"]:
            return self.send_html(gate_html(c, "সাইট পাওয়া যায়নি / বন্ধ আছে।"), 404)
        owner = {k: proj[k] for k in ("plan_id","plan_name","plan_until","plan_sites",
                                      "plan_cpanel","plan_storage_mb")}
        owner["telegram_id"] = proj["owner_tg"]
        kind = proj["kind"] or "cpanel"
        allowed = cpanel_access(c, owner) if kind == "cpanel" else \
            (str(owner["telegram_id"]) == str(ADMIN_TG_ID) or
             (setting(c, "site_hosting_on") == "1" and plan_info(c, owner)["active"]))
        if not allowed:
            return self.send_html(gate_html(c, "এই সাইটের plan-এর মেয়াদ শেষ / hosting বন্ধ আছে।"), 403)
        if not self.rate_ok("site", 600): return self.send_html("429", 429)
        want = clean_rel_path(fpath, allow_empty=True)
        if want is None: return self.send_html(gate_html(c, "ভুল লিংক।"), 404)
        # PHP app-er nijer database/session/source kokhonoi download hobe na
        if want.lower().endswith((".db", ".sqlite", ".sqlite3")) or want.startswith("."):
            return self.send_html("403", 403)
        candidates = [want] if want else ["index.php", "index.html", "index.htm"]
        if want and "." not in want.rsplit("/", 1)[-1]:
            candidates += [want + "/index.php", want + "/index.html", want + ".php", want + ".html"]
        row = None
        for cand in candidates:
            row = c.execute("SELECT * FROM cpanel_files WHERE project_id=? AND path=? AND is_dir=0",
                            (pid, cand)).fetchone()
            if row: want = cand; break
        if not row and not want:
            # index nai: jekono coding-er entry file nije khuje member link chalabe
            for cand in ("main.php", "main.html", "home.php", "home.html",
                         "app.php", "app.html", "page.php", "page.html",
                         "default.php", "default.html"):
                row = c.execute("SELECT * FROM cpanel_files WHERE project_id=? AND lower(path)=? AND is_dir=0",
                                (pid, cand)).fetchone()
                if row: want = row["path"]; break
            if not row:
                row = c.execute("""SELECT * FROM cpanel_files WHERE project_id=? AND is_dir=0
                                   AND path NOT LIKE '%/%'
                                   AND (lower(path) LIKE '%.php' OR lower(path) LIKE '%.html'
                                        OR lower(path) LIKE '%.htm')
                                   ORDER BY path LIMIT 1""", (pid,)).fetchone()
                if row: want = row["path"]
        if not row and not want:
            allf = c.execute("SELECT path,size FROM cpanel_files WHERE project_id=? AND is_dir=0 ORDER BY path",
                             (pid,)).fetchall()
            if len(allf) == 1:
                want = allf[0]["path"]
                row = c.execute("SELECT * FROM cpanel_files WHERE project_id=? AND path=? AND is_dir=0",
                                (pid, want)).fetchone()
            elif allf:
                lis = "".join(f'<li><a href="{quote(r["path"])}">{esc(r["path"])}</a> '
                              f'<span style="color:#888">{fmt_bytes(r["size"])}</span></li>' for r in allf)
                c.close()
                return self.send_html("<!doctype html><meta charset=utf-8>"
                    "<meta name=viewport content='width=device-width,initial-scale=1'>"
                    f"<title>{esc(proj['name'])}</title><body style='font-family:sans-serif;margin:28px'>"
                    f"<h2>{esc(proj['name'])}</h2><ul>{lis}</ul></body>")
        if not row and want.lower() in ("admin", "admin-panel", "adminpanel", "panel", "dashboard"):
            # Coding-e admin page nai: automatic admin link-e ei entry page khulbe.
            # Pore admin.php / admin.html / admin/index upload korle eki link-e setai cholbe.
            m_link, a_link = site_links(c, pid)
            c.execute("UPDATE cpanel_projects SET views=views+1 WHERE id=?", (pid,)); c.commit(); c.close()
            return self.send_html("<!doctype html><html lang=bn><head><meta charset=utf-8>"
                "<meta name=viewport content='width=device-width,initial-scale=1'>"
                f"<title>Admin Panel — {esc(proj['name'])}</title>"
                "<style>body{font-family:system-ui,sans-serif;margin:0;background:#f4f7ff;color:#12244d;"
                "display:grid;place-items:center;min-height:100vh;padding:18px;box-sizing:border-box}"
                ".card{background:#fff;border:1px solid #e3ebff;border-radius:20px;padding:26px;max-width:460px;"
                "width:100%;box-shadow:0 8px 28px rgba(20,50,120,.1);text-align:center}"
                "h1{font-size:22px;margin:8px 0}p{color:#5b6b8c;line-height:1.6}"
                "a{display:block;margin:10px 0;padding:13px;border-radius:14px;background:#155eef;color:#fff;"
                "text-decoration:none;font-weight:700}.mono{word-break:break-all;font-size:13px;color:#5b6b8c}</style></head><body>"
                f"<div class=card><h1>Admin Panel</h1><p><b>{esc(proj['name'])}</b></p>"
                "<p>তোমার coding-এ আলাদা admin page পাওয়া যায়নি, তাই এই Admin লিংকটা automatic তৈরি হয়েছে। "
                "cPanel File Manager-এ <b>admin.php</b> / <b>admin.html</b> / <b>admin/index.php</b> আপলোড করলেই "
                "এই একই Admin লিংকে তোমার admin panel খুলবে।</p>"
                f"<a href=\"/h/{pid}/\">Member Panel খোলো</a>"
                f"<div class=mono>Member: {esc(m_link)}<br>Admin: {esc(a_link)}</div>"
                "</div></body></html>")
        if not row:
            # PHP app upload kora file (uploads/...) materialized folder theke
            root = php_site_dir(pid); fp = os.path.join(root, want)
            if want and os.path.isfile(fp) and file_ext(want) not in SERVER_CODE_EXT and \
               os.path.realpath(fp).startswith(os.path.realpath(root) + os.sep):
                data = open(fp, "rb").read()
                ctype = mimetypes.guess_type(want)[0] or "application/octet-stream"
                c.close(); return self.send_bytes(data, ctype, cache=60)
            return self.send_html(gate_html(c, "ফাইল পাওয়া যায়নি: " + (want or "index.php")), 404)
        if file_ext(want) == "php":
            c.execute("UPDATE cpanel_projects SET views=views+1 WHERE id=?", (pid,)); c.commit()
            status, hdrs, payload = php_run(c, pid, want, self.command,
                urlparse(self.path).query, self.headers, raw, self.path,
                client_ip=self.client_ip(), host=self.headers.get("Host", ""))
            c.close(); return self.send_raw(status, hdrs, payload)
        if file_ext(want) in SERVER_CODE_EXT:
            c.close()
            return self.send_html(gate_html(c, "এটা server code — PHP ছাড়া অন্য server code এই hosting-এ run হবে না।"))
        self._csp = ("sandbox allow-scripts allow-forms allow-popups allow-modals allow-downloads; "
                     "default-src * data: blob: 'unsafe-inline' 'unsafe-eval'; frame-ancestors *")
        if want.lower().endswith((".html", ".htm")):
            c.execute("UPDATE cpanel_projects SET views=views+1 WHERE id=?", (pid,)); c.commit()
            html = make_loader(c, f"h:{pid}:{want}")
            c.close(); return self.send_html(html)
        data = bytes(row["content"] or b"")
        ctype = mimetypes.guess_type(want)[0] or "application/octet-stream"
        if want.lower().endswith(".js"): ctype = "text/javascript"
        elif want.lower().endswith(".css"): ctype = "text/css"
        elif want.lower().endswith(".svg"): ctype = "image/svg+xml"
        dl = want.rsplit("/", 1)[-1] if file_ext(want) in \
            {"zip","rar","7z","tar","gz","doc","docx","xls","xlsx","ppt","pptx","odt","apk","bin"} else ""
        c.close(); return self.send_bytes(data, ctype, cache=60, download_name=dl)
    # ---------- GET ----------
    def do_GET(self):
        uq = urlparse(self.path); p = uq.path; q = {k: v[0] for k, v in parse_qs(uq.query).items()}
        _csrf_ctx.set(self.cookie_token())
        if p.startswith("/.") or p.endswith((".py", ".db", ".env", ".sqlite", ".bak")) or \
           (p.endswith(".zip") and not p.endswith("/export.zip")) or \
           p in ("/server.py", "/Dockerfile", "/railway.json"):
            return self.send_html("403", 403)
        c = db(); u = self.user()
        msg, err = q.get("msg", ""), q.get("err", "")
        if u and u["banned"] and not is_admin(u) and not p.startswith(("/s/", "/h/")):
            return self.send_html(gate_html(c, "আইডি ব্যান করা হয়েছে। সাপোর্টে যোগাযোগ করো।"), 403)
        if u and p in ("/", "/sites", "/create", "/site-hosting", "/html-hosting", "/appearance", "/deposit", "/deposit/auto-pay", "/deposit/manual-pay", "/profile", "/plan", "/refer", "/gift", "/cpanel", "/cpanel/new", "/cpanel/my", "/bot", "/bot/new", "/bot/my") or \
           (u and (p.startswith(("/edit/", "/cpanel/", "/bot/")) or p.startswith("/deposit/verify/"))):
            missing = force_join_missing(c, u, fresh=q.get("recheck") == "1")
            if missing: return self.join_gate(c, u, missing)
        if p in ("/img/bkash.png", "/img/nagad.jpg", "/img/rocket.jpg"):
            if not u: return self.send_html("403", 403)
            fn = {"bkash": "bkash-logo.b64", "nagad": "nagad-logo.b64", "rocket": "rocket-logo.b64"}[p.split("/")[2].split(".")[0]]
            fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", fn)
            try:
                data = base64.b64decode(open(fp).read())
                return self.send_bytes(data, "image/png" if p.endswith(".png") else "image/jpeg")
            except Exception:
                return self.send_html("404", 404)
        if p.startswith("/avatar/"):
            # ID logo proxy: photo_url na thakle bot diye profile pic ene dekhabe
            # (bot token kokhonoi browser-e jabe na, server theke pic stream hobe)
            if not u: return self.send_html("403", 403)
            tg_id = p.split("/")[2] if len(p.split("/")) > 2 else ""
            if not tg_id.isdigit() or not BOT_TOKEN: return self.send_html("404", 404)
            hit = _avatar_cache.get(tg_id)
            if hit and time.time() - hit[0] < 3600:
                return self.send_bytes(hit[1], "image/jpeg", cache=3600)
            if not self.rate_ok("avatar", 60): return self.send_html("429", 429)
            try:
                r = tg_api("getUserProfilePhotos", {"user_id": int(tg_id), "limit": 1})
                photos = ((r.get("result") or {}).get("photos") or [])
                fid = photos[0][-1]["file_id"] if photos and photos[0] else ""
                r2 = tg_api("getFile", {"file_id": fid}) if fid else {}
                fpath = ((r2.get("result") or {}).get("file_path") or "")
                if not fpath: return self.send_html("404", 404)
                with urllib.request.urlopen(
                        f"https://api.telegram.org/file/bot{BOT_TOKEN}/{fpath}", timeout=15) as resp:
                    data = resp.read(2 * 1024 * 1024)
                if not data: return self.send_html("404", 404)
                _avatar_cache[tg_id] = (time.time(), data)
                return self.send_bytes(data, "image/jpeg", cache=3600)
            except Exception:
                return self.send_html("404", 404)
        if p == "/health":
            with _bot_lock:
                bots_running = sum(1 for e in _bot_procs.values() if e["proc"].poll() is None)
            return self.send_json({"ok": True, "service": "html-hosting", "db_on_volume": DATA == "/data",
                                   "bot_configured": bool(BOT_TOKEN), "public_url": bool(PUBLIC_URL),
                                   "bots_running": bots_running, "php": bool(php_binary()),
                                   "mysql": bool(_which_any(("mariadbd", "mysqld")))})
        if p.startswith("/s/"):
            sid = p[3:].strip("/")
            r = c.execute("""SELECT s.*,u.telegram_id owner_tg FROM sites s JOIN users u ON u.id=s.user_id
                             WHERE s.id=? AND s.enabled=1 AND u.banned=0""", (sid,)).fetchone()
            if not r: return self.send_html(gate_html(c, "লিংক পাওয়া যায়নি / বন্ধ আছে।"), 404)
            if setting(c, "site_hosting_on") != "1" and str(r["owner_tg"] or "") != str(ADMIN_TG_ID):
                return self.send_html(gate_html(c, "Site Hosting এখন Admin বন্ধ রেখেছে।"), 403)
            if not self.rate_ok("site", 300): return self.send_html("429", 429)
            c.execute("UPDATE sites SET views=views+1 WHERE id=?", (sid,)); c.commit()
            # Mini-bot-er moto shudhu loader: view-source-e member-er coding nai.
            # Loader ekbar-baboharer token diye server theke encoded chunk ene page banay.
            # Member-er HTML alada (opaque) origin-e cholbe: panel cookie/admin-e haat dite parbe na.
            self._csp = ("sandbox allow-scripts allow-forms allow-popups allow-modals allow-downloads; "
                         "default-src * data: blob: 'unsafe-inline' 'unsafe-eval'; frame-ancestors *")
            html = make_loader(c, sid)
            c.close(); return self.send_html(html)
        if p == "/h" or p.startswith("/h/"):
            return self.serve_h(c, p, q)
        if p == "/logout": return self.redirect("/", "token=; Path=/; Max-Age=0; SameSite=Lax")
        if not u and (p in ("/", "/sites", "/create", "/site-hosting", "/html-hosting", "/appearance", "/deposit", "/deposit/auto-pay", "/deposit/manual-pay", "/profile", "/plan", "/refer", "/gift", "/admin", "/cpanel", "/cpanel/new", "/cpanel/my", "/bot", "/bot/new", "/bot/my")
                      or p.startswith(("/edit/", "/cpanel/", "/bot/", "/admin/")) or p.startswith("/deposit/verify/")):
            # Telegram chara Chrome-e panel khulbe na, coding-o jabe na.
            return self.need_login(c)
        if p == "/":
            sites = c.execute("""SELECT (SELECT COUNT(*) FROM sites WHERE user_id=?) +
                (SELECT COUNT(*) FROM cpanel_projects WHERE user_id=?) n,
                (SELECT COALESCE(SUM(views),0) FROM sites WHERE user_id=?) +
                (SELECT COALESCE(SUM(views),0) FROM cpanel_projects WHERE user_id=?) v""",
                (u["id"], u["id"], u["id"], u["id"])).fetchone()
            dep = c.execute("SELECT COALESCE(SUM(amount),0) t FROM deposits WHERE user_id=? AND credited=1", (u["id"],)).fetchone()["t"]
            pi = plan_info(c, u); adm = is_admin(u)
            can_host = adm or pi["active"]
            plan_stat = ("সব খোলা" if adm else (f"{pi['days_left']} দিন" if pi["active"] and not pi["lifetime"]
                         else ("Lifetime" if pi["active"] else "নেই")))
            plan_sub = ("সব খোলা" if adm else (esc(pi["name"]) + " plan" if pi["active"] else "Plan কিনো"))
            if can_host:
                create_card = f"""<div class=card><div class=sec><div class="ic i1">{icon("globe",18)}</div><h3>Hosting — আলাদা Page</h3></div>
            <p class=small>যেটা চাপ দেবে সেটার আলাদা page খুলবে, ওইখানেই সব হবে।</p>
            <a class="btn bigbtn" href=/site-hosting>{icon("globe",18)} Site Hosting — All Coding</a>
            <a class="btn bigbtn btn2" href=/html-hosting>{icon("file",18)} HTML Hosting — এক পেজের লিংক</a>
            <a class="btn bigbtn btn3" href=/cpanel>{icon("server",18)} cPanel — বড় সাইট</a>
            <a class="btn bigbtn btnp" href=/bot>{icon("bot",18)} Bot Hosting — Python Bot</a></div>"""
            else:
                create_card = f"""<div class=plancard hot><div class=pname>{icon("crown",18)}Hosting করতে Plan লাগবে</div>
            <p class=small style="color:#5b6b8c">{'তোমার plan-এর মেয়াদ শেষ।' if pi['name'] else 'এখনো কোনো plan কেনা হয়নি।'} Plan কিনলেই সব coding hosting করে নিজের লিংক বানাতে পারবে।</p>
            <a class="btn bigbtn" href=/plan>{icon("crown",18)} Plan দেখো ও কিনো</a></div>"""
            home_btns = [
                ("home_btn_bot", "/bot", "bot", "i5", "Bot Hosting", not (adm or pi["bot"])),
                ("home_btn_site", "/site-hosting", "globe", "i2", "Site Hosting", not can_host),
                ("home_btn_site", "/html-hosting", "file", "i1", "HTML Hosting", not can_host),
                ("home_btn_cpanel", "/cpanel", "server", "i3", "cPanel", not (adm or pi["cpanel"])),
                ("home_btn_plan", "/plan", "crown", "i1", "Plan", False),
                ("home_btn_deposit", "/deposit/auto-pay", "bolt", "i3", "Auto Pay", setting(c,"auto_on")!="1"),
                ("home_btn_deposit", "/deposit/manual-pay", "card", "i4", "Manually Pay", setting(c,"manual_on")!="1"),
                ("home_btn_gift", "/gift", "gift", "i5", "Gift Code", setting(c,"gift_on")!="1"),
                ("home_btn_refer", "/refer", "share", "i1", "Refer আয়", setting(c,"refer_on")!="1"),
                ("home_btn_sites", "/sites", "layers", "i6", "আমার সাইট", False),
                ("home_btn_sites", "/appearance", "sliders", "i5", "Colour/Effect", False),
                ("home_btn_sites", "/profile", "user", "i6", "প্রোফাইল", False),
            ]
            big_cpanel = (f"""<a class="btn bigbtn {'btn3' if (adm or pi['cpanel']) else 'btng'}" href=/cpanel style="margin:11px 0">{icon("server" if (adm or pi['cpanel']) else "lock",19)} {'cPanel খোলো — File Manager' if (adm or pi['cpanel']) else 'cPanel (Lock) — Plan দেখো'}</a>"""
                 if setting(c,"home_btn_cpanel")=="1" else "")
            big_bot = (f"""<a class="btn bigbtn {'btnp' if (adm or pi['bot']) else 'btng'}" href=/bot style="margin:11px 0">{icon("bot" if (adm or pi['bot']) else "lock",19)} {'Bot Hosting খোলো — Python Bot' if (adm or pi['bot']) else 'Bot Hosting (Lock) — Plan দেখো'}</a>"""
                       if setting(c,"home_btn_bot")=="1" else "")
            shortcuts = '<div class=shortcuts>' + "".join(
                f'<a href="{h}"><i class={cls}>{icon(ic,20)}</i>{t}'
                + ('<small>Lock / OFF</small>' if locked else '') + '</a>'
                for key,h,ic,cls,t,locked in home_btns if setting(c,key)=="1") + '</div>'
            body = f"""<div class=welcomecard><b>Welcome, {esc(u['name'] or 'Member')}</b>
            <p>{esc(setting(c,'welcome'))}</p></div>
            {shortcuts}
            <div class=hero><div class=lab>আমার ব্যালেন্স</div><div class=amt>{money(u['balance'])}</div>
            <div class=row><a class=wbtn href=/deposit>{icon("plus",17)}ডিপোজিট</a><a class=gbtn href=/plan>{icon("crown",17)}Plan</a><a class=gbtn href=/gift>{icon("gift",17)}Gift Code</a></div></div>
            <div class=grid>
            <div class=stat><div class="ic i6">{icon("globe",19)}</div><b>{sites['n']}</b><span>মোট সাইট</span></div>
            <div class=stat><div class="ic i2">{icon("eye",19)}</div><b>{sites['v']:,}</b><span>মোট ভিউ</span></div>
            <div class=stat><div class="ic i1">{icon("crown",19)}</div><b>{plan_stat}</b><span>{plan_sub}</span></div></div>
            {create_card}
            {big_cpanel}{big_bot}
            <div class=plancard><div class=pname>{icon("gift",18)}Refer করে আয় করো</div>
            <p class=small>বন্ধুকে refer link দাও। সে plan কিনলেই তুমি bonus + commission পাবে।</p>
            <a class="btn bigbtn btnp" href=/refer>{icon("share",18)} আমার Refer Link</a></div>"""
            return self.send_html(page(c, "Home", body, u, "home", msg=msg, err=err))

        if p == "/appearance":
            try:
                cur_mode, cur_color, cur_effect = u["theme_mode"] or "white", u["theme_color"] or "blue", u["theme_effect"] or "none"
            except Exception:
                cur_mode, cur_color, cur_effect = "white", "blue", "none"
            swatches = "".join(
                f'<label style="display:block;text-align:center;cursor:pointer"><input type=radio name=theme_color value={k} {"checked" if cur_color==k else ""} style="width:auto">'
                f'<span style="display:block;height:46px;border-radius:14px;background:linear-gradient(135deg,{a},{b});margin:4px 0"></span>{label}</label>'
                for k,(label,a,b) in THEME_COLORS.items())
            effects = "".join(
                f'<label class=switch><span>{label}</span><input type=radio name=theme_effect value={k} {"checked" if cur_effect==k else ""}></label>'
                for k,label in THEME_EFFECTS.items())
            body = f"""<div class=hero><div class=lab>Colour / Effect</div><div class=amt style="font-size:27px">নিজের মতো সাজাও</div>
            <div class=row><span class=wbtn>{'কালো (Dark)' if cur_mode=='black' else 'সাদা (White)'} · {THEME_COLORS.get(cur_color,THEME_COLORS['blue'])[0]} · {THEME_EFFECTS.get(cur_effect,'')}</span></div></div>
            <form method=post action=/appearance>
            <div class=card><h3>সাদা / কালো</h3>
            <label class=switch><span>সাদা (White)</span><input type=radio name=theme_mode value=white {'checked' if cur_mode!='black' else ''}></label>
            <label class=switch><span>কালো (Black / Dark)</span><input type=radio name=theme_mode value=black {'checked' if cur_mode=='black' else ''}></label></div>
            <div class=card><h3>Colour বেছে নাও</h3><div style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px">{swatches}</div></div>
            <div class=card><h3>Effect বেছে নাও</h3>{effects}</div>
            <button class=bigbtn>{icon("check",18)} Save করো — সব Panel-এ লাগবে</button></form>
            <p class=small>Member Panel, Site Hosting, cPanel আর Bot Hosting — সব জায়গায় তোমার colour/effect থাকবে। Admin Panel আলাদা সাদাই থাকবে।</p>"""
            return self.send_html(page(c, "Colour / Effect", body, u, "appearance", msg=msg, err=err))
        if p == "/gift":
            mine = ""
            for r in c.execute("""SELECT gr.*,g.code FROM gift_redemptions gr
                                  JOIN gift_codes g ON g.id=gr.gift_id
                                  WHERE gr.user_id=? ORDER BY gr.id DESC LIMIT 30""", (u["id"],)).fetchall():
                mine += f"""<div class=card><div class=row><b class=mono>{esc(r['code'])}</b>
                <span class="badge on">Redeem হয়েছে</span></div>
                <div class=small>{money(r['amount']) + ' ব্যালেন্স' if r['amount'] else ''}{' · ' + esc(r['plan_name']) + ' plan' if r['plan_name'] else ''} · {fmt_date(r['created'])}</div></div>"""
            off = "" if setting(c,"gift_on")=="1" else '<div class=err>Gift Code এখন Admin বন্ধ রেখেছে।</div>'
            body = f"""{off}<div class=hero><div class=lab>Gift Code</div><div class=amt>{money(u['balance'])}</div>
            <div class=row><span class=wbtn>{icon("gift",17)}Code দিয়ে ব্যালেন্স / Plan নাও</span></div></div>
            <div class=card><div class=sec><div class="ic i5">{icon("gift",18)}</div><h3>Gift Code Redeem করো</h3></div>
            <form method=post action=/gift/redeem>
            <label>Gift Code</label><input name=code required placeholder="GIFT-XXXX-XXXX-XXXX" style="text-transform:uppercase">
            <button class="bigbtn btnp">{icon("gift",18)} Redeem করো</button></form>
            <p class=small>একটা code এক ID থেকে একবারই redeem হবে। Code-এ ব্যালেন্স থাকলে ব্যালেন্সে যোগ হবে,
            plan থাকলে plan চালু হবে (মেয়াদ থাকলে দিন যোগ হবে)।</p></div>
            <h2>আমার Redeem History</h2>{mine or '<div class=card>এখনো কোনো Gift Code redeem করোনি।</div>'}"""
            return self.send_html(page(c, "Gift Code", body, u, "gift", msg=msg, err=err))
        if p == "/refer":
            code = u["ref_code"] or ""
            bot_un = setting(c, "bot_username")
            link = f"https://t.me/{bot_un}?start=ref_{code}" if bot_un else code
            total_ref = c.execute("SELECT COUNT(*) n FROM users WHERE referred_by=?", (u["id"],)).fetchone()["n"]
            buyers = c.execute("""SELECT COUNT(DISTINCT buyer_id) n FROM refer_earnings
                                  WHERE referrer_id=? AND kind='bonus'""", (u["id"],)).fetchone()["n"]
            bonus = setting(c, "refer_bonus"); pct = setting(c, "refer_percent")
            rows = ""
            for r in c.execute("""SELECT name,telegram_id,created FROM users WHERE referred_by=?
                                  ORDER BY id DESC LIMIT 50""", (u["id"],)).fetchall():
                rows += f"""<div class=card><b>{esc(r['name'] or 'Member')}</b>
                <div class=small>ID: {esc(r['telegram_id'] or '-')} · {fmt_date(r['created'])}</div></div>"""
            share = "https://t.me/share/url?url=" + quote(link) + "&text=" + quote("HTML Hosting — plan কিনে নিজের লিংক বানাও")
            off = "" if setting(c, "refer_on") == "1" else '<div class=err>Refer এখন বন্ধ আছে।</div>'
            body = f"""{off}<div class=hero><div class=lab>Refer আয়</div><div class=amt>{money(u['refer_earned'])}</div>
            <div class=row><span class=wbtn>{icon("users",17)}{total_ref} জন refer</span>
            <span class=gbtn>{icon("crown",17)}{buyers} জন plan কিনেছে</span></div></div>
            <div class=card><div class=sec><div class="ic i5">{icon("gift",18)}</div><h3>আমার Refer Link</h3></div>
            <div class=refcode>{esc(link)}</div>
            <div class=row><button class=btnp onclick="copyTxt('{esc(link)}')">{icon("copy",16)}Copy Link</button>
            <a class="btn btn2" href="{esc(share)}" target=_blank>{icon("share",16)}Share করো</a></div>
            <p class=small>বন্ধু এই link দিয়ে বটে ঢুকে plan কিনলে প্রথমবার <b>{money(bonus)}</b> bonus,
            আর প্রতি plan কেনায় <b>{esc(pct)}%</b> commission সরাসরি তোমার ব্যালেন্সে যোগ হবে।</p></div>
            <h2>আমার Refer করা Member ({total_ref})</h2>
            {rows or '<div class=card>এখনো কেউ refer link দিয়ে আসেনি। Link শেয়ার করো!</div>'}"""
            return self.send_html(page(c, "Refer", body, u, "refer", msg=msg, err=err))
        if p == "/plan":
            pi = plan_info(c, u)
            n = c.execute("SELECT COUNT(*) n FROM sites WHERE user_id=?", (u["id"],)).fetchone()["n"]
            if is_admin(u):
                cur = f"""<div class=plancard hot><div class=pname>{icon("shield",18)}সব খোলা</div>
                <div class=pprice style="font-size:24px">সব খোলা</div>
                <div class=pfeat>{icon("check",16)}Unlimited সাইট hosting, plan লাগবে না</div></div>"""
            elif pi["active"]:
                lim = pi["sites"]
                pct = min(100, int(n * 100 / lim)) if lim else 0
                cur = f"""<div class=plancard hot><div class=pname>{icon("crown",18)}আমার Plan — {esc(pi['name'])}</div>
                <div class=pprice style="font-size:25px">{'Lifetime' if pi['lifetime'] else str(pi['days_left']) + ' দিন বাকি'}</div>
                <div class=small>মেয়াদ: {fmt_date(pi['until'])} · সাইট: {n}/{'Unlimited' if not lim else lim}</div>
                {f'<div class=progress><i style="width:{pct}%"></i></div>' if lim else ''}
                <div class=pfeat>{icon("check",16)}Hosting চালু আছে</div>
                <div class=pfeat>{icon("server" if pi['cpanel'] else "lock",16)}{'cPanel চালু — Storage ' + ('Unlimited' if not pi['storage_mb'] else str(pi['storage_mb']) + ' MB') if pi['cpanel'] else 'cPanel Lock — cPanel-ওয়ালা plan কিনলে খুলবে'}</div>
                <div class=pfeat>{icon("bot" if pi['bot'] else "lock",16)}{'Bot Hosting চালু — ' + ('Unlimited' if not pi['bot_limit'] else str(pi['bot_limit'])) + 'টা Python bot' if pi['bot'] else 'Bot Hosting Lock — Bot Hosting-ওয়ালা plan কিনলে খুলবে'}</div>
                <div class=row>{'<a class="btn btn3" href=/cpanel>' + icon("server",16) + ' cPanel খোলো</a>' if pi['cpanel'] else ''}{'<a class="btn btnp" href=/bot>' + icon("bot",16) + ' Bot Hosting খোলো</a>' if pi['bot'] else ''}</div></div>"""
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
                <div class=pfeat>{icon("check",16)}All Coding Hosting — ZIP/সব ফাইল, নিজের লিংক</div>
                {'<div class=pfeat>' + icon("server",16) + 'cPanel — বড় সাইট, File Manager, Storage ' + ('Unlimited' if not pl['storage_mb'] else str(pl['storage_mb']) + ' MB') + '</div>' if pl['cpanel'] else '<div class=pfeat>' + icon("lock",16) + 'cPanel নেই (All Coding Hosting চলবে)</div>'}
                {'<div class=pfeat>' + icon("bot",16) + 'Bot Hosting — ' + ('Unlimited' if not pl['bot_limit'] else str(pl['bot_limit'])) + 'টা Python bot, 24 ঘণ্টা চালু</div>' if pl['bot'] else '<div class=pfeat>' + icon("lock",16) + 'Bot Hosting নেই</div>'}
                {btn}</div>"""
            body = f"""<div class=hero><div class=lab>আমার ব্যালেন্স</div><div class=amt>{money(u['balance'])}</div>
            <div class=row><a class=wbtn href=/deposit>{icon("plus",17)}ডিপোজিট</a></div></div>
            {cur}<h2>Plan কিনো</h2>{cards or '<div class=card>Plan এখনো সেট হয়নি, Admin-কে বলো।</div>'}"""
            return self.send_html(page(c, "Plan", body, u, "plan", msg=msg, err=err))
        if p == "/sites":
            sites = c.execute("SELECT * FROM sites WHERE user_id=? ORDER BY created DESC", (u["id"],)).fetchall()
            items = ""
            for pr in c.execute("""SELECT * FROM cpanel_projects WHERE user_id=?
                                   AND COALESCE(kind,'cpanel')='hosting' ORDER BY created DESC""",
                                (u["id"],)).fetchall():
                nf = c.execute("SELECT COUNT(*) n,COALESCE(SUM(size),0) t FROM cpanel_files WHERE project_id=? AND is_dir=0",
                               (pr["id"],)).fetchone()
                link = (PUBLIC_URL or "") + f"/h/{pr['id']}/"
                m_link, a_link = php_links(c, pr['id'])
                items += f"""<div class=card><div class=row><b>{esc(pr['name'])}</b>
                <span class="badge {'on' if pr['enabled'] else 'off'}">{'ON' if pr['enabled'] else 'OFF'}</span>
                <span class=badge style="background:#e0e7ff;color:#3730a3">All Coding</span>
                <span class=small>{nf['n']} ফাইল · {fmt_bytes(nf['t'])} · {icon("eye",15)} {pr['views']}</span></div>
                <div class=mono>Member: <a href=/h/{pr['id']}/ target=_blank>{esc(m_link or link)}</a></div>
                <div class=mono>Admin: <a href="{esc(a_link)}" target=_blank>{esc(a_link)}</a></div>
                <div class=row><button class=btn2 onclick="copyTxt('{esc(m_link or link)}')">{icon("copy",16)}Member Link Copy</button>
                <button class=btn2 onclick="copyTxt('{esc(a_link)}')">{icon("copy",16)}Admin Link Copy</button>
                <a class="btn btng" href=/hosting/{pr['id']}/export.zip>{icon("archive",16)}ZIP Download</a>
                <form class=inline method=post action=/hosting/{pr['id']}/toggle><button class=btns>{'OFF করো' if pr['enabled'] else 'ON করো'}</button></form>
                <form class=inline method=post action=/hosting/{pr['id']}/delete onsubmit="return confirm('Site + sob file delete hobe?')"><button class=btnr>{icon("trash",16)}Delete</button></form></div></div>"""
            for s_ in sites:
                link = (PUBLIC_URL or "") + f"/s/{s_['id']}"
                items += f"""<div class=card><div class=row><b>{esc(s_['name'])}</b>
                <span class="badge {'on' if s_['enabled'] else 'off'}">{'ON' if s_['enabled'] else 'OFF'}</span>
                <span class=small>{icon("eye",15)} {s_['views']}</span></div>
                <div class=mono><a href=/s/{s_['id']} target=_blank>{esc(link)}</a></div>
                <div class=row><button class=btn2 onclick="copyTxt('{esc(link)}')">{icon("copy",16)}Copy Link</button>
                <a class="btn btng" href=/edit/{s_['id']}>{icon("edit",16)}Edit</a>
                <form class=inline method=post action=/toggle/{s_['id']}><button class=btns>{'OFF করো' if s_['enabled'] else 'ON করো'}</button></form>
                <form class=inline method=post action=/delete/{s_['id']} onsubmit="return confirm('Delete hobe?')"><button class=btnr>{icon("trash",16)}Delete</button></form></div></div>"""
            pi_s = plan_info(c, u)
            cp_btn = (f'<a class="btn bigbtn btn3" href=/cpanel style="margin:4px 0 11px">{icon("server",19)} cPanel খোলো — File Manager</a>'
                      if (is_admin(u) or pi_s["cpanel"]) else
                      f'<a class="btn bigbtn btng" href=/cpanel style="margin:4px 0 11px">{icon("lock",19)} cPanel (Lock) — Plan দেখো</a>')
            bot_btn = (f'<a class="btn bigbtn btnp" href=/bot style="margin:4px 0 11px">{icon("bot",19)} Bot Hosting খোলো — Python Bot</a>'
                       if (is_admin(u) or pi_s["bot"]) else
                       f'<a class="btn bigbtn btng" href=/bot style="margin:4px 0 11px">{icon("lock",19)} Bot Hosting (Lock) — Plan দেখো</a>')
            return self.send_html(page(c, "My Sites", "<h2>আমার সাইট</h2>" + cp_btn + bot_btn +
                (items or "<div class=card>এখনো সাইট নেই। <a href=/site-hosting>তৈরি করো</a></div>"),
                u, "sites", msg=msg, err=err))
        if p == "/create":
            body = f"""<div class=card><h2>কোন Hosting করবে?</h2><p class=small>প্রতিটার আলাদা page খুলবে।</p>
            <a class="btn bigbtn" href=/site-hosting>{icon("globe",18)} Site Hosting — All Coding</a>
            <a class="btn bigbtn btn2" href=/html-hosting>{icon("file",18)} HTML Hosting — এক পেজ</a>
            <a class="btn bigbtn btn3" href=/cpanel>{icon("server",18)} cPanel</a>
            <a class="btn bigbtn btnp" href=/bot>{icon("bot",18)} Bot Hosting</a></div>"""
            return self.send_html(page(c, "Hosting", body, u, "create", msg=msg, err=err))
        if p in ("/site-hosting", "/html-hosting") or p.startswith("/edit/"):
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
            host_box = "" if (s or p != "/site-hosting") else f"""<div class=card hostbox><div class=sec><div class="ic i1">{icon("globe",18)}</div><h3>All Coding Hosting</h3></div>
            <p class=small>যেকোনো coding দিলেই automatic সব হয়ে যাবে — সাইট run হবে, Member Panel + Admin Panel দুই লিংক তৈরি হয়ে যাবে।</p>
            <label>সাইটের নাম</label><input class=hname placeholder="যেমন: My Website">
            <div class=upload onclick="this.parentNode.querySelector('.hfiles').click()"><b>{icon("archive",18)} ZIP / সব Coding ফাইল আপলোড</b><span class=hfname>ট্যাপ করে ZIP বা ফাইল সিলেক্ট করো (মোট সর্বোচ্চ 11 MB)</span></div>
            <input type=file class=hfiles multiple style="display:none"
              onchange="this.parentNode.querySelector('.hfname').textContent=[].slice.call(this.files).map(function(f){{return f.name;}}).join(', ')">
            <button class=bigbtn onclick="hostingCreate(this)">{icon("bolt",18)} Hosting করে লিংক তৈরি করুন</button>
            <div class="small hmsg" style="margin-top:8px"></div>
            <p class=small>যেকোনো coding-এ automatic hosting — Member + Admin দুই লিংক তৈরি হয়ে যাবে, দুটোই copy করা যাবে।</p></div>"""
            html_card = "" if p == "/site-hosting" else f"""<div class=card><h2>{'Edit' if s else 'এক পেজের HTML লিংক'}</h2>
            {'' if s else f"<p class=small>Plan: <b>{'সব খোলা' if is_admin(u) else esc(plan_info(c,u)['name'])}</b> · ব্যালেন্স: <b>{money(u['balance'])}</b></p>"}
            <form method=post action={'/edit/'+s['id'] if s else '/create'}>
            <label>Page name</label><input name=name value="{esc(s['name']) if s else ''}" required>
            <label>HTML file upload (চাইলে)</label><input type=file accept=".html,.htm" onchange="var f=this.files[0];if(f)f.text().then(t=>document.getElementById('html').value=t)">
            <label>HTML code</label><textarea id=html name=html rows=9 required placeholder='&lt;html&gt;...'>{esc(s['html']) if s else ''}</textarea>
            <button class=bigbtn>{icon("check" if s else "bolt",18)} {'Save' if s else 'লিংক তৈরি করুন'}</button></form></div>"""
            body = host_box + html_card
            title_p = "Site Hosting" if p == "/site-hosting" else ("HTML Hosting" if p == "/html-hosting" else "Edit")
            return self.send_html(page(c, title_p, body, u, "create" if p == "/site-hosting" else "html", msg=msg, err=err))
        if p in ("/deposit", "/deposit/auto-pay", "/deposit/manual-pay"):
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
            auto_card = f"""<div class=card><div class=sec><div class="ic i3">{icon("bolt",18)}</div><h3>Auto Pay</h3></div>
            <div class=row style="margin:4px 0 10px">{logo_row}</div>
            <form method=post action=/deposit/auto>
            <label>Amount (৳)</label><input name=amount type=number step=any required>
            <label>Method</label><select name=method><option value=bkash>bKash</option><option value=nagad>Nagad</option><option value=rocket>Rocket</option></select>
            <button class=bigbtn>{icon("bolt",18)} Auto Pay — Payment Link বানাও</button></form></div>""" if setting(c, 'auto_on') == '1' else '<div class=card>Auto deposit এখন বন্ধ আছে।</div>'
            manual_card = f"""<div class=card><div class=sec><div class="ic i4">{icon("card",18)}</div><h3>Manually Pay</h3></div>
            <p class=small>নিচের নম্বরে টাকা পাঠিয়ে TrxID দাও। Admin approve করলে ব্যালেন্স যোগ হবে।</p>{nums}
            <form method=post action=/deposit/manual><label>Amount (৳)</label><input name=amount type=number step=any required>
            <label>Method</label><select name=method><option value=bkash>bKash</option><option value=nagad>Nagad</option><option value=rocket>Rocket</option></select>
            <label>TrxID</label><input name=trx_id required><button class=bigbtn>{icon("check",18)} Submit</button></form></div>""" if setting(c, 'manual_on') == '1' else '<div class=card>Manual deposit এখন বন্ধ আছে।</div>'
            dtype = "auto" if p.endswith("/auto-pay") else ("manual" if p.endswith("/manual-pay") else q.get("type", ""))
            pay_btns = f"""<div class=row style="margin:2px 0 12px">
            <a class="btn bigbtn btn3" style="flex:1;min-width:140px" href="/deposit/auto-pay">{icon("bolt",19)} Auto Pay</a>
            <a class="btn bigbtn btng" style="flex:1;min-width:140px" href="/deposit/manual-pay">{icon("card",19)} Manually Pay</a></div>"""
            chosen = auto_card if dtype == "auto" else (manual_card if dtype == "manual" else "")
            body = f"""<div class=hero><div class=lab>বর্তমান ব্যালেন্স</div><div class=amt>{money(u['balance'])}</div>
            <div class=row><a class=gbtn href=/plan>{icon("crown",17)}Plan কিনো</a></div></div>
            {pay_btns}{chosen}
            <h3>Deposit History</h3>{hist or '<div class=card>এখনো deposit নেই</div>'}"""
            return self.send_html(page(c, "Deposit", body, u, "deposit", msg=msg, err=err))
        if p.startswith("/deposit/verify/"):
            if not u: return self.need_login(c)
            return self.auto_verify(c, u, int(p.rsplit("/", 1)[1]))
        if p == "/profile":
            n = c.execute("SELECT COUNT(*) n FROM sites WHERE user_id=?", (u["id"],)).fetchone()["n"]
            pi = plan_info(c, u)
            if is_admin(u):
                plan_line = "সব খোলা — plan লাগবে না"
            elif pi["active"]:
                plan_line = (f"{esc(pi['name'])} plan · {'Lifetime' if pi['lifetime'] else str(pi['days_left']) + ' দিন বাকি'} · "
                             f"সাইট {n}/{'Unlimited' if not pi['sites'] else pi['sites']} · "
                             f"{'cPanel চালু, Storage ' + ('Unlimited' if not pi['storage_mb'] else str(pi['storage_mb']) + ' MB') if pi['cpanel'] else 'cPanel Lock'} · "
                             f"{'Bot Hosting চালু (' + ('Unlimited' if not pi['bot_limit'] else str(pi['bot_limit'])) + ' bot)' if pi['bot'] else 'Bot Hosting Lock'}")
            else:
                plan_line = "Plan নেই — hosting করতে plan কিনো" if not pi["name"] else f"{esc(pi['name'])} plan-এর মেয়াদ শেষ"
            body = f"""<div class=card style="text-align:center">
            <div style="display:flex;justify-content:center">{avatar_html(u, 78)}</div>
            <h2>Welcome, {esc(u['name'] or 'Member')}</h2>
            <div class=sub>{esc(setting(c,'welcome'))}</div>
            <div class=sub>{esc(('@' + u['username'] + ' · ') if u['username'] else '')}ID: {esc(u['telegram_id'] or u['id'])}</div></div>
            <div class=hero><div class=lab>আমার ব্যালেন্স</div><div class=amt>{money(u['balance'])}</div>
            <div class=row><a class=wbtn href=/deposit>{icon("plus",17)}ডিপোজিট</a><a class=gbtn href=/sites>{icon("globe",17)}আমার সাইট ({n})</a></div></div>
            <div class=plancard><div class=pname>{icon("crown",18)}আমার Plan</div>
            <p class=small style="color:#5b6b8c">{plan_line}</p>
            <a class="btn bigbtn" href=/plan>{icon("crown",18)} Plan দেখো / কিনো</a></div>
            <div class=plancard><div class=pname>{icon("gift",18)}Refer আয় — {money(u['refer_earned'])}</div>
            <p class=small>Refer link শেয়ার করে bonus + commission আয় করো।</p>
            <a class="btn bigbtn btnp" href=/refer>{icon("share",18)} Refer Link দেখো</a></div>
            <a class="btn bigbtn btnp" href=/gift style="margin:11px 0">{icon("gift",19)} Gift Code Redeem করো</a>
            <a class="btn bigbtn btn2" href=/appearance style="margin:11px 0">{icon("sliders",19)} Colour / Effect — সাদা/কালো সাজাও</a>
            <a class="btn bigbtn {'btn3' if (is_admin(u) or pi['cpanel']) else 'btng'}" href=/cpanel style="margin:11px 0">{icon("server" if (is_admin(u) or pi['cpanel']) else "lock",19)} {'cPanel খোলো — File Manager' if (is_admin(u) or pi['cpanel']) else 'cPanel (Lock) — Plan দেখো'}</a>
            <a class="btn bigbtn {'btnp' if (is_admin(u) or pi['bot']) else 'btng'}" href=/bot style="margin:11px 0">{icon("bot" if (is_admin(u) or pi['bot']) else "lock",19)} {'Bot Hosting খোলো — Python Bot' if (is_admin(u) or pi['bot']) else 'Bot Hosting (Lock) — Plan দেখো'}</a>
"""
            return self.send_html(page(c, "Profile", body, u, "profile", msg=msg, err=err))
        mh = re.match(r"^/hosting/([A-Za-z0-9]+)/export\.zip$", p)
        if mh:
            pr = c.execute("""SELECT * FROM cpanel_projects WHERE id=? AND user_id=?
                              AND COALESCE(kind,'cpanel')='hosting'""", (mh.group(1), u["id"])).fetchone()
            if not pr: return self.send_html("404", 404)
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for r in c.execute("SELECT * FROM cpanel_files WHERE project_id=? AND is_dir=0", (pr["id"],)):
                    z.writestr(r["path"], bytes(r["content"] or b""))
            return self.send_bytes(buf.getvalue(), "application/zip", cache=0,
                                   download_name=f"{pr['name']}.zip")
        if p in ("/bot", "/bot/new", "/bot/my"):
            return self.bot_home(c, u, msg, err, view="new" if p.endswith("/new") else ("my" if p.endswith("/my") else "dash"))
        mo = re.match(r"^/bot/([A-Za-z0-9]+)/open$", p)
        if mo:
            if not bot_access(c, u): return self.bot_lock(c, u)
            pr_o = c.execute("SELECT * FROM bot_projects WHERE id=? AND user_id=?", (mo.group(1), u["id"])).fetchone()
            if not pr_o: return self.redirect("/bot/my?err=" + quote("Bot পাওয়া যায়নি"))
            uname_o = pr_o["bot_username"] or ""
            if not uname_o:
                tok_o = str(bot_env_load(c, pr_o).get("BOT_TOKEN", ""))
                uname_o = _member_bot_username(tok_o)
                if uname_o:
                    c.execute("UPDATE bot_projects SET bot_username=? WHERE id=?", (uname_o, pr_o["id"])); c.commit()
            if uname_o: return self.redirect(f"https://t.me/{uname_o}")
            return self.redirect(f"/bot/{pr_o['id']}?err=" + quote("Bot Open হবে না — আগে ঠিক BOT_TOKEN বসাও"))
        mb = re.match(r"^/bot/([A-Za-z0-9]+)(?:/(edit|export\.zip))?$", p)
        if mb:
            pid_b, act_b = mb.groups()
            if act_b == "edit": return self.bot_edit(c, u, pid_b, q, msg, err)
            if act_b == "export.zip":
                if not bot_access(c, u): return self.bot_lock(c, u)
                pr = c.execute("SELECT * FROM bot_projects WHERE id=? AND user_id=?", (pid_b, u["id"])).fetchone()
                if not pr: return self.send_html("404", 404)
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                    for r in c.execute("SELECT * FROM bot_files WHERE project_id=?", (pid_b,)):
                        z.writestr(r["path"], bytes(r["content"] or b""))
                return self.send_bytes(buf.getvalue(), "application/zip", cache=0,
                                       download_name=f"{pr['name']}.zip")
            return self.bot_detail(c, u, pid_b, msg, err)
        if p in ("/cpanel", "/cpanel/new", "/cpanel/my"):
            return self.cpanel_home(c, u, msg, err, view="new" if p.endswith("/new") else ("my" if p.endswith("/my") else "dash"))
        mcp = re.match(r"^/cpanel/([A-Za-z0-9]+)(?:/(edit|download|export\.zip))?$", p)
        if mcp:
            pid, act = mcp.groups()
            if act == "edit": return self.cpanel_edit(c, u, pid, q, msg, err)
            if act in ("download", "export.zip"):
                if not cpanel_access(c, u): return self.cpanel_lock(c, u)
                pr = c.execute("SELECT * FROM cpanel_projects WHERE id=? AND user_id=? AND COALESCE(kind,'cpanel')='cpanel'", (pid, u["id"])).fetchone()
                if not pr: return self.send_html("404", 404)
                if act == "export.zip":
                    buf = io.BytesIO()
                    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                        for r in c.execute("SELECT * FROM cpanel_files WHERE project_id=? AND is_dir=0", (pid,)):
                            z.writestr(r["path"], bytes(r["content"] or b""))
                    return self.send_bytes(buf.getvalue(), "application/zip", cache=0,
                                           download_name=f"{pr['name']}.zip")
                path = clean_rel_path(q.get("path", ""))
                r = c.execute("SELECT * FROM cpanel_files WHERE project_id=? AND path=? AND is_dir=0",
                              (pid, path or "")).fetchone() if path else None
                if not r: return self.send_html("404", 404)
                return self.send_bytes(bytes(r["content"] or b""),
                                       mimetypes.guess_type(path)[0] or "application/octet-stream",
                                       cache=0, download_name=path.rsplit("/", 1)[-1])
            return self.cpanel_manager(c, u, pid, q, msg, err)
        madm = re.match(r"^/admin/download/(site|cpanel|bot)/([A-Za-z0-9]+)$", p)
        if madm:
            if not is_admin(u):
                return self.send_html(gate_html(c, "শুধু Admin ঢুকতে পারবে।"), 403)
            kind_a, ident_a = madm.groups()
            if kind_a == "site":
                r = c.execute("SELECT * FROM sites WHERE id=?", (ident_a,)).fetchone()
                if not r: return self.send_html("404", 404)
                return self.send_bytes((r["html"] or "").encode(), "text/html", cache=0,
                                       download_name=f"{r['name']}.html")
            tbl = "cpanel_files" if kind_a == "cpanel" else "bot_files"
            pr = c.execute(f"SELECT * FROM {'cpanel_projects' if kind_a=='cpanel' else 'bot_projects'} WHERE id=?",
                           (ident_a,)).fetchone()
            if not pr: return self.send_html("404", 404)
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for r in c.execute(f"SELECT * FROM {tbl} WHERE project_id=?" +
                                   (" AND is_dir=0" if kind_a == "cpanel" else ""), (ident_a,)):
                    z.writestr(r["path"], bytes(r["content"] or b""))
            return self.send_bytes(buf.getvalue(), "application/zip", cache=0,
                                   download_name=f"{pr['name']}.zip")
        if p == "/admin":
            if not is_admin(u):
                return self.send_html(gate_html(c, "শুধু Admin ঢুকতে পারবে।"), 403)
            tab = q.get("tab", "dash"); return self.send_html(admin_page(c, tab, self.admin_body(c, tab), msg=msg, err=err))
        return self.send_html("404", 404)

    # ---------- cPanel pages ----------
    def cpanel_lock(self, c, u, msg="", err=""):
        pi = plan_info(c, u)
        if setting(c, "cpanel_on") != "1" and not is_admin(u):
            why = "cPanel এখন Admin বন্ধ রেখেছে। পরে আবার দেখো, তোমার ফাইল থাকবে।"
        elif pi["active"]:
            why = f"তোমার <b>{esc(pi['name'])}</b> plan-এ cPanel নেই। cPanel আছে এমন plan কিনলেই খুলবে।"
        elif pi["name"]:
            why = f"তোমার <b>{esc(pi['name'])}</b> plan-এর মেয়াদ শেষ। আবার plan কিনলেই cPanel খুলবে।"
        else:
            why = "cPanel শুধু cPanel-ওয়ালা plan কিনলেই খুলবে।"
        cards = ""
        for pl in c.execute("SELECT * FROM plans WHERE enabled=1 AND cpanel=1 ORDER BY price").fetchall():
            cards += f"""<div class=plancard><div class=pname>{icon("server",18)}{esc(pl['name'])} — cPanel আছে</div>
            <div class=pprice>{money(pl['price'])}<span> / {pl['days']} দিন</span></div>
            <div class=pfeat>{icon("check",16)}cPanel File Manager + বড় সাইট hosting</div>
            <div class=pfeat>{icon("check",16)}Storage: {'Unlimited' if not pl['storage_mb'] else str(pl['storage_mb']) + ' MB'} · সাইট: {'Unlimited' if not pl['site_limit'] else pl['site_limit']}টা</div>
            <a class="btn bigbtn" href=/plan>{icon("crown",18)} এই Plan কিনো</a></div>"""
        body = f"""<div class=card style="text-align:center;padding:30px 18px">
        <div style="margin:auto;width:72px;height:72px;border-radius:20px;display:grid;place-items:center;color:#fff;background:linear-gradient(135deg,#fb923c,#ea580c)">{icon("lock",34)}</div>
        <h2>cPanel Lock আছে</h2><p class=small style="color:#5b6b8c">{why}</p>
        <p class=small>ব্যালেন্স: <b>{money(u['balance'])}</b> · ব্যালেন্স কম হলে আগে ডিপোজিট করো।</p>
        <div class=row style="justify-content:center"><a class="btn btng" href=/deposit>{icon("wallet",17)}ডিপোজিট</a>
        <a class=btn href=/plan>{icon("crown",17)}সব Plan দেখো</a></div></div>
        <h2>cPanel-ওয়ালা Plan</h2>{cards or '<div class=card>এখনো cPanel-ওয়ালা plan সেট হয়নি, Admin-কে বলো।</div>'}"""
        return self.send_html(cpanel_page(c, u, "cPanel Lock", body, tab="home", msg=msg, err=err))

    def cpanel_home(self, c, u, msg="", err="", view="dash"):
        if not cpanel_access(c, u): return self.cpanel_lock(c, u, msg, err)
        used = cpanel_used(c, u["id"]); limit = cpanel_storage_limit(c, u)
        pi = plan_info(c, u)
        pct = min(100, int(used * 100 / limit)) if limit else 0
        rows = ""
        for pr in c.execute("SELECT * FROM cpanel_projects WHERE user_id=? AND COALESCE(kind,'cpanel')='cpanel' ORDER BY created DESC", (u["id"],)).fetchall():
            nf = c.execute("SELECT COUNT(*) n,COALESCE(SUM(size),0) t FROM cpanel_files WHERE project_id=? AND is_dir=0",
                           (pr["id"],)).fetchone()
            link = (PUBLIC_URL or "") + f"/h/{pr['id']}/"
            m_link, a_link = site_links(c, pr['id'])
            rows += f"""<div class=card><div class=row><div class="ic i3" style="width:38px;height:38px;border-radius:12px;display:grid;place-items:center;color:#fff">{icon("server",19)}</div>
            <div style="flex:1;min-width:140px"><b>{esc(pr['name'])}</b>
            <span class="badge {'on' if pr['enabled'] else 'off'}">{'ON' if pr['enabled'] else 'OFF'}</span>
            <div class=small>{nf['n']}টা ফাইল · {fmt_bytes(nf['t'])} · {icon("eye",14)} {pr['views']}</div></div></div>
            <div class=mono>Member: <a href=/h/{pr['id']}/ target=_blank>{esc(m_link or link)}</a></div>
            <div class=mono>Admin: <a href="{esc(a_link)}" target=_blank>{esc(a_link)}</a></div>
            <div class=row><a class="btn btn3" href=/cpanel/{pr['id']}>{icon("folder",16)}File Manager</a>
            <button class=btn2 onclick="copyTxt('{esc(m_link or link)}')">{icon("copy",16)}Member Link Copy</button>
            <button class=btn2 onclick="copyTxt('{esc(a_link)}')">{icon("copy",16)}Admin Link Copy</button>
            <a class="btn btng" href=/h/{pr['id']}/ target=_blank>{icon("eye",16)}সাইট খোলো</a>
            <form class=inline method=post action=/cpanel/{pr['id']}/toggle><button class=btns>{'OFF করো' if pr['enabled'] else 'ON করো'}</button></form>
            <form class=inline method=post action=/cpanel/{pr['id']}/delete onsubmit="return confirm('Site + sob file delete hobe?')"><button class=btnr>{icon("trash",16)}Delete</button></form></div></div>"""
        hero = f"""<div class=hero><div class=lab>cPanel — বড় সাইট hosting</div>
        <div class=amt style="font-size:27px">{'সব খোলা — plan লাগবে না' if is_admin(u) else esc(pi['name']) + ' plan'}</div>
        <div class=row><span class=wbtn>{icon("archive",16)}Storage {fmt_bytes(used)}{' / ' + fmt_bytes(limit) if limit else ' / Unlimited'}</span></div>
        {f'<div class=progress style="margin-top:12px"><i style="width:{pct}%"></i></div>' if limit else ''}</div>
        <div class=card><h3>আলাদা Page</h3>
        <a class="btn bigbtn btn3" href=/cpanel/new>{icon("plus",18)} নতুন সাইট তৈরি</a>
        <a class="btn bigbtn btn2" href=/cpanel/my>{icon("globe",18)} আমার cPanel সাইট</a></div>"""
        create = f"""<div class=card id=create><div class=sec><div class="ic i3">{icon("plus",18)}</div><h3>নতুন বড় সাইট তৈরি</h3></div>
        <form method=post action=/cpanel/create><label>সাইটের নাম</label>
        <input name=name required placeholder="যেমন: My Big Website">
        <button class=bigbtn>{icon("server",18)} সাইট তৈরি করো</button></form>
        <p class=small>সাইট তৈরি হলে File Manager-এ সব coding ফাইল/folder/ZIP আপলোড করে বড় সাইট চালাতে পারবে। লিংক হবে /h/ছোট-id/ ধরনের।</p></div>"""
        listing = f"<h2 id=sites>আমার cPanel সাইট</h2>" + (rows or '<div class=card>এখনো cPanel সাইট নেই। <a href=/cpanel/new>নতুন তৈরি করো</a></div>')
        body = create if view == "new" else (listing if view == "my" else hero)
        title_v = "নতুন cPanel সাইট" if view == "new" else ("আমার cPanel সাইট" if view == "my" else "cPanel Dashboard")
        return self.send_html(cpanel_page(c, u, title_v, body, tab=view if view in ("new","my") else "home", msg=msg, err=err))

    def cpanel_manager(self, c, u, pid, q, msg="", err=""):
        if not cpanel_access(c, u): return self.cpanel_lock(c, u, msg, err)
        pr = c.execute("SELECT * FROM cpanel_projects WHERE id=? AND user_id=? AND COALESCE(kind,'cpanel')='cpanel'", (pid, u["id"])).fetchone()
        if not pr: return self.redirect("/cpanel?err=" + quote("সাইট পাওয়া যায়নি"))
        cur = clean_rel_path(q.get("dir", ""), allow_empty=True) or ""
        allf = c.execute("SELECT * FROM cpanel_files WHERE project_id=? ORDER BY path", (pid,)).fetchall()
        prefix = (cur + "/") if cur else ""
        folders, files = {}, []
        for r in allf:
            if cur and not r["path"].startswith(prefix): continue
            rest = r["path"][len(prefix):]
            if "/" in rest:
                folders.setdefault(rest.split("/")[0], True)
            elif r["is_dir"]:
                folders.setdefault(rest, True)
            else:
                files.append(r)
        crumbs = f'<a href=/cpanel/{pid}>public_html</a>'
        acc = ""
        for part in ([x for x in cur.split("/") if x] if cur else []):
            acc = (acc + "/" + part) if acc else part
            crumbs += f' / <a href="/cpanel/{pid}?dir={quote(acc)}">{esc(part)}</a>'
        back = ""
        if cur:
            parent = cur.rsplit("/", 1)[0] if "/" in cur else ""
            back = f'<a class="btn btns" href="/cpanel/{pid}?dir={quote(parent)}">{icon("back",16)}পেছনে</a>'
        rows = ""
        for name in sorted(folders):
            fpath = prefix + name
            rows += f"""<div class=card><div class=row>
            <div class="ic i1" style="width:38px;height:38px;border-radius:12px;display:grid;place-items:center">{icon("folder",19)}</div>
            <div style="flex:1;min-width:130px"><b>{esc(name)}/</b><div class=small>Folder</div></div>
            <a class="btn btn2" href="/cpanel/{pid}?dir={quote(fpath)}">খোলো</a></div>
            <form method=post action=/cpanel/{pid}/rename class=row><input type=hidden name=path value="{esc(fpath)}">
            <input type=hidden name=dir value="{esc(cur)}"><input name=new_name value="{esc(name)}" style="width:150px">
            <button class=btns>Rename</button></form>
            <form method=post action=/cpanel/{pid}/delete-file onsubmit="return confirm('Folder + bhitore sob delete hobe?')">
            <input type=hidden name=path value="{esc(fpath)}"><input type=hidden name=dir value="{esc(cur)}">
            <button class=btnr>{icon("trash",15)}Folder Delete</button></form></div>"""
        for r in files:
            name = r["path"].rsplit("/", 1)[-1]
            ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
            edit = (f'<a class="btn btng" href="/cpanel/{pid}/edit?path={quote(r["path"])}">{icon("edit",15)}Edit</a>'
                    if ext in CPANEL_TEXT_EXT and r["size"] <= 1024 * 1024 else "")
            rows += f"""<div class=card><div class=row>
            <div class="ic i2" style="width:38px;height:38px;border-radius:12px;display:grid;place-items:center;color:#fff">{icon("file",19)}</div>
            <div style="flex:1;min-width:130px"><b>{esc(name)}</b>
            <div class=small>{fmt_bytes(r['size'])} · {fmt_date(r['updated'])}</div></div>
            {edit}<a class="btn btns" href="/cpanel/{pid}/download?path={quote(r['path'])}">{icon("download",15)}</a>
            <a class="btn btn3" href="/h/{pid}/{quote(r['path'])}" target=_blank>{icon("eye",15)}</a></div>
            <form method=post action=/cpanel/{pid}/rename class=row><input type=hidden name=path value="{esc(r['path'])}">
            <input type=hidden name=dir value="{esc(cur)}"><input name=new_name value="{esc(name)}" style="width:170px">
            <button class=btns>Rename</button></form>
            <form method=post action=/cpanel/{pid}/delete-file onsubmit="return confirm('File delete hobe?')">
            <input type=hidden name=path value="{esc(r['path'])}"><input type=hidden name=dir value="{esc(cur)}">
            <button class=btnr>{icon("trash",15)}Delete</button></form></div>"""
        used = cpanel_used(c, u["id"]); limit = cpanel_storage_limit(c, u)
        link = (PUBLIC_URL or "") + f"/h/{pid}/"
        m_link, a_link = php_links(c, pid)
        body = f"""<div class=card><div class=row><a class="btn btns" href=/cpanel>{icon("back",16)}cPanel</a>{back}
        <b style="font-size:17px">{esc(pr['name'])}</b>
        <span class="badge {'on' if pr['enabled'] else 'off'}">{'ON' if pr['enabled'] else 'OFF'}</span></div>
        <div class=mono>Member Panel: <a href=/h/{pid}/ target=_blank>{esc(m_link or link)}</a></div>
        <div class=mono>Admin Panel: <a href="{esc(a_link)}" target=_blank>{esc(a_link)}</a></div>
        <div class=small>Storage: {fmt_bytes(used)}{' / ' + fmt_bytes(limit) if limit else ' / Unlimited'} · ভিউ {pr['views']}</div>
        <div class=row><button class=btn2 onclick="copyTxt('{esc(m_link or link)}')">{icon("copy",15)}Member Link Copy</button>
        <button class=btn2 onclick="copyTxt('{esc(a_link)}')">{icon("copy",15)}Admin Link Copy</button>
        <a class="btn btng" href=/cpanel/{pid}/export.zip>{icon("archive",15)}ZIP Download</a></div>
        <div class=small style="margin-top:8px">{crumbs}</div></div>
        <div class=card><div class=sec><div class="ic i3">{icon("upload",18)}</div><h3>Upload — ফাইল / Folder / ZIP</h3></div>
        <div class=row>
        <label class="btn btn3" style="cursor:pointer">{icon("file",16)}ফাইল আপলোড<input type=file id=upFiles multiple style="display:none"></label>
        <label class="btn btn2" style="cursor:pointer">{icon("folder",16)}Folder আপলোড<input type=file id=upDir webkitdirectory style="display:none"></label>
        <label class="btn btng" style="cursor:pointer">{icon("archive",16)}ZIP আপলোড<input type=file id=upZip accept=".zip" style="display:none"></label></div>
        <div id=upMsg class=small style="margin-top:8px">HTML/CSS/JS/PHP/Python/ছবি — সব coding ফাইল একসাথে আপলোড হবে। যেকোনো coding (ZIP/ফাইল/folder) দিলেই automatic extract/run + Member + Admin দুই লিংক তৈরি হবে। এক ফাইল সর্বোচ্চ 10 MB।</div></div>
        <div class=grid2>
        <div class=card><h3>{icon("file",17)} নতুন ফাইল</h3>
        <form method=post action=/cpanel/{pid}/new-file><input type=hidden name=dir value="{esc(cur)}">
        <input name=name required placeholder="যেমন: about.html"><button class=bigbtn>ফাইল বানাও</button></form></div>
        <div class=card><h3>{icon("folder",17)} নতুন Folder</h3>
        <form method=post action=/cpanel/{pid}/new-folder><input type=hidden name=dir value="{esc(cur)}">
        <input name=name required placeholder="যেমন: images"><button class="bigbtn btn2">Folder বানাও</button></form></div></div>
        <h2>File Manager — {esc(cur or 'public_html')}</h2>
        {rows or '<div class=card>এই folder খালি। উপরে Upload করো।</div>'}
        <script>
        var CUR={json.dumps(cur)}, PID={json.dumps(pid)};
        function b64(buf){{var b=new Uint8Array(buf),s='';for(var i=0;i<b.length;i+=8192)s+=String.fromCharCode.apply(null,b.subarray(i,i+8192));return btoa(s);}}
        async function sendOne(path,file,isZip,msg){{
          var data=b64(await file.arrayBuffer());
          var csrf=(document.querySelector('meta[name=csrf]')||{{}}).content||'';
          var r=await fetch('/cpanel/'+PID+'/upload',{{method:'POST',
            headers:{{'Content-Type':'application/json','X-CSRF':csrf}},
            body:JSON.stringify({{path:path,dir:CUR,zip:!!isZip,data:data}})}});
          var j=await r.json().catch(function(){{return {{}}}});
          if(!r.ok||!j.ok)throw new Error(j.msg||('Upload hoy ni: '+path));
          msg.textContent='হয়ে গেছে! '+(j.member_link?'Member: '+j.member_link+' ':'')+(j.admin_link?'Admin: '+j.admin_link:'');
        }}
        async function handle(input,mode){{
          var msg=document.getElementById('upMsg');var files=[].slice.call(input.files||[]);
          if(!files.length)return;
          try{{
            for(var i=0;i<files.length;i++){{
              var f=files[i];var path=f.webkitRelativePath||f.name;
              if(mode=='dir'){{var parts=path.split('/');if(parts.length>1)parts.shift();path=parts.join('/');}}
              msg.textContent='Upload হচ্ছে ('+(i+1)+'/'+files.length+'): '+path;
              await sendOne(path,f,mode=='zip',msg);
            }}
            msg.textContent+=' — লিংক উপরে তৈরি হয়েছে।';setTimeout(function(){{location.reload();}},2500);
          }}catch(e){{msg.textContent=e.message;msg.style.color='#be123c';}}
          input.value='';
        }}
        document.getElementById('upFiles').onchange=function(){{handle(this,'file');}};
        document.getElementById('upDir').onchange=function(){{handle(this,'dir');}};
        document.getElementById('upZip').onchange=function(){{handle(this,'zip');}};
        </script>"""
        return self.send_html(cpanel_page(c, u, "File Manager", body, tab="manager", msg=msg, err=err, pid=pid))

    def cpanel_edit(self, c, u, pid, q, msg="", err=""):
        if not cpanel_access(c, u): return self.cpanel_lock(c, u, msg, err)
        pr = c.execute("SELECT * FROM cpanel_projects WHERE id=? AND user_id=? AND COALESCE(kind,'cpanel')='cpanel'", (pid, u["id"])).fetchone()
        path = clean_rel_path(q.get("path", ""))
        if not pr or not path: return self.redirect("/cpanel?err=" + quote("ফাইল পাওয়া যায়নি"))
        r = c.execute("SELECT * FROM cpanel_files WHERE project_id=? AND path=? AND is_dir=0",
                      (pid, path)).fetchone()
        if not r: return self.redirect(f"/cpanel/{pid}?err=" + quote("ফাইল পাওয়া যায়নি"))
        try: text = bytes(r["content"] or b"").decode()
        except Exception: return self.redirect(f"/cpanel/{pid}?err=" + quote("এই ফাইল edit করা যাবে না"))
        parent = path.rsplit("/", 1)[0] if "/" in path else ""
        body = f"""<div class=card><div class=row><a class="btn btns" href="/cpanel/{pid}?dir={quote(parent)}">{icon("back",16)}File Manager</a>
        <b>{esc(path)}</b><span class=small>{fmt_bytes(r['size'])}</span></div>
        <form method=post action=/cpanel/{pid}/save><input type=hidden name=path value="{esc(path)}">
        <textarea name=content rows=18 style="font-family:monospace;font-size:13px">{esc(text)}</textarea>
        <button class=bigbtn>{icon("check",18)} Save করো</button></form></div>"""
        return self.send_html(cpanel_page(c, u, "Edit File", body, tab="manager", msg=msg, err=err, pid=pid))

    # ---------- Bot Hosting pages ----------
    def bot_lock(self, c, u, msg="", err=""):
        pi = plan_info(c, u)
        if setting(c, "bot_hosting_on") != "1" and not is_admin(u):
            why = "Bot Hosting এখন Admin বন্ধ রেখেছে। পরে আবার দেখো।"
        elif pi["active"]:
            why = f"তোমার <b>{esc(pi['name'])}</b> plan-এ Bot Hosting নেই। Bot Hosting আছে এমন plan কিনলেই খুলবে।"
        elif pi["name"]:
            why = f"তোমার <b>{esc(pi['name'])}</b> plan-এর মেয়াদ শেষ। আবার plan কিনলেই Bot Hosting খুলবে, bot আবার চালু হবে।"
        else:
            why = "Bot Hosting শুধু Bot Hosting-ওয়ালা plan কিনলেই খুলবে।"
        cards = ""
        for pl in c.execute("SELECT * FROM plans WHERE enabled=1 AND bot=1 ORDER BY price").fetchall():
            cards += f"""<div class=plancard><div class=pname>{icon("bot",18)}{esc(pl['name'])} — Bot Hosting আছে</div>
            <div class=pprice>{money(pl['price'])}<span> / {pl['days']} দিন</span></div>
            <div class=pfeat>{icon("check",16)}Python bot hosting — {'Unlimited' if not pl['bot_limit'] else pl['bot_limit']}টা bot, 24 ঘণ্টা চালু</div>
            <div class=pfeat>{icon("check",16)}Start/Stop/Restart + Log, crash হলে auto-restart</div>
            <a class="btn bigbtn" href=/plan>{icon("crown",18)} এই Plan কিনো</a></div>"""
        body = f"""<div class=card style="text-align:center;padding:30px 18px">
        <div style="margin:auto;width:72px;height:72px;border-radius:20px;display:grid;place-items:center;color:#fff;background:linear-gradient(135deg,#fb923c,#ea580c)">{icon("lock",34)}</div>
        <h2>Bot Hosting Lock আছে</h2><p class=small style="color:#5b6b8c">{why}</p>
        <p class=small>ব্যালেন্স: <b>{money(u['balance'])}</b> · ব্যালেন্স কম হলে আগে ডিপোজিট করো।</p>
        <div class=row style="justify-content:center"><a class="btn btng" href=/deposit>{icon("wallet",17)}ডিপোজিট</a>
        <a class=btn href=/plan>{icon("crown",17)}সব Plan দেখো</a></div></div>
        <h2>Bot Hosting-ওয়ালা Plan</h2>{cards or '<div class=card>এখনো Bot Hosting-ওয়ালা plan সেট হয়নি, Admin-কে বলো।</div>'}"""
        return self.send_html(bot_page(c, u, "Bot Hosting Lock", body, tab="home", msg=msg, err=err))

    def bot_home(self, c, u, msg="", err="", view="dash"):
        if not bot_access(c, u): return self.bot_lock(c, u, msg, err)
        pi = plan_info(c, u); adm = is_admin(u)
        limit = bot_limit(c, u); n = bot_count(c, u["id"])
        rows = ""; running = 0
        for pr in c.execute("SELECT * FROM bot_projects WHERE user_id=? ORDER BY created DESC", (u["id"],)).fetchall():
            st = bot_live_status(pr); running += 1 if st == "running" else 0
            nf = c.execute("SELECT COUNT(*) n,COALESCE(SUM(size),0) t FROM bot_files WHERE project_id=?",
                           (pr["id"],)).fetchone()
            dot = "run" if st == "running" else ("err" if st == "error" else "stop")
            label = "চলছে" if st == "running" else ("Error" if st == "error" else "বন্ধ")
            rows += f"""<div class=card><div class=row><div class="ic i5" style="width:38px;height:38px;border-radius:12px;display:grid;place-items:center;color:#fff">{icon("bot",19)}</div>
            <div style="flex:1;min-width:140px"><b>{esc(pr['name'])}</b>
            <span class="badge {'on' if st=='running' else ('off' if st=='error' else 'pend')}"><span class="dot {dot}"></span>{label}</span>
            <div class=small>{esc(pr['entry'] or 'main.py')} · {nf['n']}টা ফাইল · {fmt_bytes(nf['t'])}</div>
            {f'<div class=small style="color:#be123c">{esc(pr["last_error"])}</div>' if pr['last_error'] and st != 'running' else ''}</div></div>
            <div class=small>হিসাব: {('চলছে ' + fmt_uptime(time.time() - pr['started_at'])) if st=='running' and pr['started_at'] else 'এখন চলছে না'} · Restart {pr['restarts']} বার · তৈরি {fmt_date(pr['created'])}{(' · @' + esc(pr['bot_username'])) if pr['bot_username'] else ''}</div>
            <div class=row><a class="btn btn3" href=/bot/{pr['id']}/open target=_blank>{icon("send",16)}Bot Open</a>
            <a class="btn btnp" href=/bot/{pr['id']}>{icon("bot",16)}Bot Panel</a>
            <form class=inline method=post action=/bot/{pr['id']}/toggle><button class=btns>{'OFF করো' if pr['enabled'] else 'ON করো'}</button></form>
            {f'<form class=inline method=post action=/bot/{pr["id"]}/stop><button class=btnr>{icon("x",16)}Stop</button></form>' if st == 'running' else f'<form class=inline method=post action=/bot/{pr["id"]}/start><button class=btn3>{icon("bolt",16)}Start</button></form>'}
            <form class=inline method=post action=/bot/{pr['id']}/restart><button class=btn2>{icon("refresh",16)}Restart</button></form>
            <form class=inline method=post action=/bot/{pr['id']}/delete onsubmit="return confirm('Bot + sob file delete hobe?')"><button class=btnr>{icon("trash",16)}Delete</button></form></div></div>"""
        plan_txt = ("সব খোলা — plan লাগবে না" if adm else
                    f"{esc(pi['name'])} plan · {'Lifetime' if pi['lifetime'] else str(pi['days_left']) + ' দিন বাকি'} · "
                    f"Bot {n}/{'Unlimited' if not limit else limit}")
        hero = f"""<div class=hero><div class=lab>Bot Hosting — Python Bot</div>
        <div class=amt>{running}টা bot চলছে</div>
        <div class=row><span class=wbtn>{icon("bot",17)}{plan_txt}</span></div></div>
        <div class=grid>
        <div class=stat><div class="ic i5">{icon("bot",18)}</div><b>{n}</b><span>মোট Bot</span></div>
        <div class=stat><div class="ic i3">{icon("bolt",18)}</div><b>{running}</b><span>চলছে</span></div>
        <div class=stat><div class="ic i1">{icon("crown",18)}</div><b>{'Unlimited' if not limit else limit}</b><span>Bot Limit</span></div></div>
        <div class=card><h3>আলাদা Page</h3>
        <a class="btn bigbtn btnp" href=/bot/new>{icon("plus",18)} নতুন Bot তৈরি — Auto Hosting</a>
        <a class="btn bigbtn btn2" href=/bot/my>{icon("bot",18)} আমার Bot — হিসাব / ON-OFF / Delete</a></div>"""
        create = f"""<div class=card botbox id=create><div class=sec><div class="ic i5">{icon("plus",18)}</div><h3>নতুন Python Bot — Auto Hosting</h3></div>
        <p class=small><b>Bot-এর নাম + hosting ফাইল দিলেই auto hosting হয়ে চালু হবে।</b> BOT_TOKEN থাকলে দাও, Bot Open button-এ সোজা তোমার bot খুলবে।</p>
        <label>Bot-এর নাম</label><input class=bname placeholder="যেমন: My Telegram Bot">
        <label>BOT_TOKEN (BotFather থেকে — chat-এ দিও না, এখানেই দাও)</label>
        <input class=btoken type=password autocomplete=off placeholder="123456789:AA...">
        <label>আরো Env (চাইলে, প্রতি line-এ KEY=VALUE)</label>
        <textarea class=benv rows=3 placeholder="KEY=VALUE"></textarea>
        <div class=upload onclick="this.parentNode.querySelector('.bfiles').click()"><b>{icon("archive",18)} Bot ZIP / Python ফাইল আপলোড</b><span class=bfname>ট্যাপ করে ZIP বা .py ফাইল সিলেক্ট করো (মোট সর্বোচ্চ 11 MB)</span></div>
        <input type=file class=bfiles multiple style="display:none"
          onchange="this.parentNode.querySelector('.bfname').textContent=[].slice.call(this.files).map(function(f){{return f.name;}}).join(', ')">
        <input type=checkbox class=bstart checked style="display:none">
        <button class="bigbtn btnp" onclick="botCreate(this)">{icon("bot",18)} Auto Hosting করে চালু করুন</button>
        <div class="small bmsg" style="margin-top:8px"></div>
        <p class=small>ZIP-এ <b>main.py</b> (বা bot.py) থাকতে হবে। <b>requirements.txt</b> থাকলে package নিজে install হবে।
        Token/env encrypted থাকে, panel-এ masked দেখায়, log-এও token লুকানো থাকে।
        Plan-এর মেয়াদ শেষ হলে bot বন্ধ হবে, ফাইল থাকবে — আবার plan কিনলে চালু হবে।</p></div>"""
        listing = f"<h2 id=bots>আমার Bot</h2>" + (rows or '<div class=card>এখনো bot নেই। <a href=/bot/new>নতুন Bot তৈরি করো</a></div>')
        body = create if view == "new" else (listing if view == "my" else hero)
        title_v = "নতুন Bot তৈরি" if view == "new" else ("আমার Bot" if view == "my" else "Bot Hosting")
        return self.send_html(bot_page(c, u, title_v, body, tab=view if view in ("new","my") else "home", msg=msg, err=err))

    def bot_detail(self, c, u, pid, msg="", err=""):
        if not bot_access(c, u): return self.bot_lock(c, u, msg, err)
        pr = c.execute("SELECT * FROM bot_projects WHERE id=? AND user_id=?", (pid, u["id"])).fetchone()
        if not pr: return self.redirect("/bot?err=" + quote("Bot পাওয়া যায়নি"))
        st = bot_live_status(pr)
        dot = "run" if st == "running" else ("err" if st == "error" else "stop")
        label = "চলছে (Running)" if st == "running" else ("Error — log দেখো" if st == "error" else "বন্ধ (Stopped)")
        files = c.execute("SELECT * FROM bot_files WHERE project_id=? ORDER BY path", (pid,)).fetchall()
        env = bot_env_load(c, pr)
        tok = str(env.get("BOT_TOKEN", ""))
        tok_txt = ("সেট আছে ••••" + esc(tok[-4:])) if tok else "সেট নেই"
        other_keys = [k for k in env if k != "BOT_TOKEN"]
        py_files = [r["path"] for r in files if r["path"].lower().endswith(".py")]
        entry_opts = "".join(f'<option value="{esc(pth)}" {"selected" if pth == pr["entry"] else ""}>{esc(pth)}</option>'
                             for pth in py_files)
        file_rows = ""
        for r in files:
            edit = (f'<a class="btn btng" href="/bot/{pid}/edit?path={quote(r["path"])}">{icon("edit",15)}Edit</a>'
                    if file_ext(r["path"]) in BOT_TEXT_EXT and r["size"] <= 1024 * 1024 else "")
            file_rows += f"""<div class=card style="padding:12px 14px"><div class=row>
            <div style="flex:1;min-width:150px">{f'<a href="/bot/{pid}/edit?path={quote(r["path"])}" style="text-decoration:none"><b class=mono>{esc(r["path"])}</b></a>' if edit else f'<b class=mono>{esc(r["path"])}</b>'}
            <div class=small>{fmt_bytes(r['size'])}</div></div>{edit}
            <form class=inline method=post action=/bot/{pid}/delete-file onsubmit="return confirm('File delete hobe?')">
            <input type=hidden name=path value="{esc(r['path'])}"><button class=btnr>{icon("trash",15)}Delete</button></form></div></div>"""
        log = bot_log_tail(c, pr)
        body = f"""<div class=hero><div class=lab>Python Bot</div><div class=amt>{esc(pr['name'])}</div>
        <div class=row><span class=wbtn><span class="dot {dot}"></span>{label}</span>
        <span class=gbtn>{icon("file",16)}{esc(pr['entry'] or 'main.py')}</span>
        {f'<span class=gbtn>@{esc(pr["bot_username"])}</span>' if pr['bot_username'] else ''}</div></div>
        <div class=grid>
        <div class=stat><div class="ic i3">{icon("clock",18)}</div><b style="font-size:14px">{fmt_uptime(time.time() - pr['started_at']) if st=='running' and pr['started_at'] else 'বন্ধ'}</b><span>চলার হিসাব</span></div>
        <div class=stat><div class="ic i2">{icon("refresh",18)}</div><b>{pr['restarts']}</b><span>Restart বার</span></div>
        <div class=stat><div class="ic i1">{icon("file",18)}</div><b>{len(files)}</b><span>ফাইল · {fmt_bytes(sum(r['size'] or 0 for r in files))}</span></div></div>
        {f'<div class=err>{esc(pr["last_error"])}</div>' if pr['last_error'] and st != 'running' else ''}
        <div class=card><div class=row>
        <a class="btn btn3" href=/bot/{pid}/open target=_blank>{icon("send",17)}Bot Open</a>
        <form class=inline method=post action=/bot/{pid}/toggle><button class=btns>{'OFF করো' if pr['enabled'] else 'ON করো'}</button></form>
        <form class=inline method=post action=/bot/{pid}/start><button class=btn3>{icon("bolt",17)}Start</button></form>
        <form class=inline method=post action=/bot/{pid}/restart><button class=btn2>{icon("refresh",17)}Restart</button></form>
        <form class=inline method=post action=/bot/{pid}/stop><button class=btnr>{icon("x",17)}Stop</button></form>
        <a class="btn btng" href=/bot/{pid}/export.zip>{icon("archive",17)}ZIP Download</a></div>
        <p class=small>Crash হলে নিজে auto-restart হবে (ঘণ্টায় সর্বোচ্চ 5 বার)। Server restart হলেও চালু bot আবার উঠবে।
        Plan-এর মেয়াদ শেষ / ব্যান হলে bot বন্ধ হবে।</p></div>
        <div class=card><div class=sec><div class="ic i6">{icon("file",18)}</div><h3>Bot Log</h3></div>
        <pre class=log>{esc(log) or 'এখনো log নেই — Start দিলে এখানে দেখাবে।'}</pre>
        <a class="btn btn2" href=/bot/{pid}>{icon("refresh",16)}Log Refresh</a></div>
        <div class=card><div class=sec><div class="ic i1">{icon("lock",18)}</div><h3>BOT_TOKEN / Env</h3></div>
        <form method=post action=/bot/{pid}/env>
        <label>BOT_TOKEN — {tok_txt} (নতুন বসালে বদলাবে, খালি রাখলে আগেরটাই থাকবে)</label>
        <input name=bot_token type=password autocomplete=off placeholder="নতুন BOT_TOKEN (চাইলে)">
        <label>আরো Env — এখন আছে: {esc(", ".join(other_keys)) or "নেই"} (খালি রাখলে আগের env থাকবে, নতুন লিখলে পুরোটা বদলাবে)</label>
        <textarea name=env rows=3 placeholder="KEY=VALUE"></textarea>
        <label>Main file (entry)</label><select name=entry>{entry_opts}</select>
        <button class=bigbtn>{icon("check",17)} Save করে Restart</button></form>
        <p class=small>Token/env encrypted থাকে, কাউকে দেখানো হয় না। Chat-এ token দিও না।</p></div>
        <div class=card botbox><div class=sec><div class="ic i3">{icon("upload",18)}</div><h3>নতুন ফাইল আপলোড (সব বদলে যাবে)</h3></div>
        <div class=upload onclick="this.parentNode.querySelector('.bfiles').click()"><b>{icon("archive",18)} Bot ZIP / Python ফাইল</b><span class=bfname>ট্যাপ করে সিলেক্ট করো (মোট সর্বোচ্চ 11 MB)</span></div>
        <input type=file class=bfiles multiple style="display:none"
          onchange="this.parentNode.querySelector('.bfname').textContent=[].slice.call(this.files).map(function(f){{return f.name;}}).join(', ')">
        <button class="bigbtn btn3" onclick="botUpload(this,'{pid}')">{icon("upload",17)} Upload করে Restart</button>
        <div class="small bmsg" style="margin-top:8px"></div></div>
        <h2>Bot-এর ফাইল ({len(files)})</h2>{file_rows or '<div class=card>ফাইল নেই</div>'}
        <div class=card><form method=post action=/bot/{pid}/delete onsubmit="return confirm('Bot + sob file delete hobe?')">
        <button class="bigbtn btnr">{icon("trash",17)} Bot Delete করো</button></form></div>"""
        return self.send_html(bot_page(c, u, pr["name"], body, tab="detail", msg=msg, err=err, pid=pid))

    def bot_edit(self, c, u, pid, q, msg="", err=""):
        if not bot_access(c, u): return self.bot_lock(c, u)
        pr = c.execute("SELECT * FROM bot_projects WHERE id=? AND user_id=?", (pid, u["id"])).fetchone()
        path = clean_rel_path(q.get("path", ""))
        if not pr or not path: return self.redirect("/bot?err=" + quote("ফাইল পাওয়া যায়নি"))
        r = c.execute("SELECT * FROM bot_files WHERE project_id=? AND path=?", (pid, path)).fetchone()
        if not r: return self.redirect(f"/bot/{pid}?err=" + quote("ফাইল পাওয়া যায়নি"))
        try: text = bytes(r["content"] or b"").decode()
        except Exception: return self.redirect(f"/bot/{pid}?err=" + quote("এই ফাইল edit করা যাবে না"))
        body = f"""<div class=card><div class=row><a class="btn btns" href=/bot/{pid}>{icon("back",16)}Bot-এ ফিরো</a>
        <b class=mono>{esc(path)}</b></div>
        <form method=post action=/bot/{pid}/save-file><input type=hidden name=path value="{esc(path)}">
        <textarea class=code name=content rows=18>{esc(text)}</textarea>
        <button class=bigbtn>{icon("check",17)} Save করে Restart</button></form></div>"""
        return self.send_html(bot_page(c, u, "Edit File", body, tab="detail", msg=msg, err=err, pid=pid))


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
                {'<span class="badge on">ADMIN — টাকা কাটবে না, সব খোলা</span>' if str(usr['telegram_id'] or '')==str(ADMIN_TG_ID) else ''}
                <div class=small>ব্যালেন্স {money(usr['balance'])} · সাইট {n} · TG {esc(usr['telegram_id'] or '-')}</div>
                <div class=small>Plan: <b>{plan_txt}</b> · cPanel: <b>{'চালু' if upi['cpanel'] else 'Lock'}</b>
                {'· Storage ' + fmt_bytes(cpanel_used(c, usr['id'])) + (' / ' + str(upi['storage_mb']) + ' MB' if upi['storage_mb'] else '') if upi['cpanel'] else ''} · Bot Hosting: <b>{'চালু (' + str(bot_count(c, usr['id'])) + '/' + ('Unlimited' if not upi['bot_limit'] else str(upi['bot_limit'])) + ')' if upi['bot'] else 'Lock'}</b> · Refer: {c.execute("SELECT COUNT(*) n FROM users WHERE referred_by=?", (usr["id"],)).fetchone()["n"]} জন · আয় {money(usr["refer_earned"])}</div>
                <form method=post action=/admin/give-plan class=row><input type=hidden name=user_id value={usr['id']}>
                <select name=plan_id style="width:auto;flex:1;min-width:170px">{plan_opts}</select>
                <button class=btng>{icon("crown",16)}Plan দাও (free)</button></form>
                <form method=post action=/admin/balance class=row><input type=hidden name=user_id value={usr['id']}>
                <input name=amount type=number step=any placeholder='৳ পরিমাণ' style="width:130px" required>
                <button name=act value=add class=btn3>যোগ</button><button name=act value=cut class=btnr>কাটো</button>
                <button name=act value=set class=btn2>Set</button></form>
                <div class=row><form class=inline method=post action=/admin/ban/{usr['id']}><button class=btng>{'Unban' if usr['banned'] else 'Ban'}</button></form>
                <form class=inline method=post action=/admin/del-user/{usr['id']} onsubmit="return confirm('User + sob site delete hobe?')"><button class=btnr>Delete User</button></form></div></div>"""
            return "<h2>Users</h2>" + rows
        if tab == "sites":
            rows = ""
            for s in c.execute("SELECT s.*,u.email,u.name uname,u.telegram_id utg FROM sites s JOIN users u ON u.id=s.user_id ORDER BY s.created DESC").fetchall():
                rows += f"""<div class=card><b>{esc(s['name'])}</b> <span class="badge {'on' if s['enabled'] else 'off'}">{'ON' if s['enabled'] else 'OFF'}</span>
                <div class=small>/s/{s['id']} · {esc(s['uname'] or s['email'])} · TG {esc(s['utg'] or '-')} · views {s['views']}</div>
                <div class=row><a class="btn btn2" href=/s/{s['id']} target=_blank>খোলো</a>
                <a class="btn btng" href=/admin/download/site/{s['id']}>{icon("archive",15)}HTML Download</a>
                <form class=inline method=post action=/admin/toggle-site/{s['id']}><button class=btng>ON/OFF</button></form>
                <form class=inline method=post action=/admin/del-site/{s['id']} onsubmit="return confirm('Delete hobe?')"><button class=btnr>Delete</button></form></div></div>"""
            bulk = f"""<div class=card><h3>সব Site একসাথে Control</h3>
            <div class=switch><label>Site Hosting global ON (OFF করলে member-এর সব site link বন্ধ, তোমারটা চলবে)</label></div>
            <form method=post action=/admin/hosting-settings><input type=hidden name=which value=site>
            <div class=switch><label>Site Hosting ON</label><input type=checkbox name=site_hosting_on {'checked' if setting(c,'site_hosting_on')=='1' else ''}></div>
            <button class=bigbtn>Save</button></form>
            <div class=row style="margin-top:8px">
            <form class=inline method=post action=/admin/all-sites-off onsubmit="return confirm('Sob site OFF hobe?')"><button class=btnr>সব Site OFF করো</button></form>
            <form class=inline method=post action=/admin/all-sites-on><button class=btn3>সব Site ON করো</button></form></div></div>"""
            return "<h2>সব Sites — Full Control</h2>" + bulk + (rows or "<div class=card>সাইট নেই</div>")
        if tab == "cpanel":
            rows = ""
            for pr in c.execute("""SELECT pr.*,u.email,u.name uname,u.telegram_id utg FROM cpanel_projects pr
                                   JOIN users u ON u.id=pr.user_id ORDER BY pr.created DESC""").fetchall():
                nf = c.execute("SELECT COUNT(*) n,COALESCE(SUM(size),0) t FROM cpanel_files WHERE project_id=? AND is_dir=0",
                               (pr["id"],)).fetchone()
                rows += f"""<div class=card><b>{esc(pr['name'])}</b>
                <span class="badge {'on' if pr['enabled'] else 'off'}">{'ON' if pr['enabled'] else 'OFF'}</span>
                <span class=badge style="background:#e0e7ff;color:#3730a3">{'All Coding' if (pr['kind'] or 'cpanel')=='hosting' else 'cPanel'}</span>
                <div class=small>/h/{pr['id']}/ · {esc(pr['uname'] or pr['email'])} · TG {esc(pr['utg'] or '-')} · {nf['n']} ফাইল · {fmt_bytes(nf['t'])} · views {pr['views']}</div>
                <div class=row><a class="btn btn2" href=/h/{pr['id']}/ target=_blank>খোলো</a>
                <a class="btn btng" href=/admin/download/cpanel/{pr['id']}>{icon("archive",15)}ZIP Download</a>
                <form class=inline method=post action=/admin/toggle-cpanel/{pr['id']}><button class=btng>ON/OFF</button></form>
                <form class=inline method=post action=/admin/del-cpanel/{pr['id']} onsubmit="return confirm('Site + sob file delete hobe?')"><button class=btnr>Delete</button></form></div></div>"""
            tot = c.execute("""SELECT (SELECT COUNT(*) FROM cpanel_projects) n,
                (SELECT COALESCE(SUM(size),0) FROM cpanel_files WHERE is_dir=0) t,
                (SELECT COUNT(*) FROM users WHERE plan_cpanel=1 AND (plan_until=0 OR plan_until>?)) cp""",
                (int(time.time()),)).fetchone()
            return f"""<h2>cPanel + All Coding Sites</h2><div class=grid>
            <div class=stat><div class="ic i3">{icon("server",18)}</div><b>{tot['n']}</b><span>cPanel সাইট</span></div>
            <div class=stat><div class="ic i4">{icon("archive",18)}</div><b>{fmt_bytes(tot['t'])}</b><span>মোট storage ব্যবহার</span></div>
            <div class=stat><div class="ic i1">{icon("crown",18)}</div><b>{tot['cp']}</b><span>cPanel plan member</span></div></div>
            <div class=card><h3>সব cPanel / All Coding একসাথে Control</h3>
            <form method=post action=/admin/hosting-settings><input type=hidden name=which value=cpanel>
            <div class=switch><label>cPanel global ON (OFF করলে member cPanel বন্ধ, তোমারটা খোলা)</label>
            <input type=checkbox name=cpanel_on {'checked' if setting(c,'cpanel_on')=='1' else ''}></div>
            <button class=bigbtn>Save</button></form>
            <div class=row style="margin-top:8px">
            <form class=inline method=post action=/admin/all-cpanel-off onsubmit="return confirm('Sob cPanel/hosting site OFF hobe?')"><button class=btnr>সব OFF করো</button></form>
            <form class=inline method=post action=/admin/all-cpanel-on><button class=btn3>সব ON করো</button></form></div></div>
            {rows or '<div class=card>এখনো cPanel সাইট নেই</div>'}"""
        if tab == "bots":
            rows = ""
            for pr in c.execute("""SELECT bp.*,u.email,u.name uname,u.telegram_id utg FROM bot_projects bp
                                   JOIN users u ON u.id=bp.user_id ORDER BY bp.created DESC""").fetchall():
                st = bot_live_status(pr)
                nf = c.execute("SELECT COUNT(*) n,COALESCE(SUM(size),0) t FROM bot_files WHERE project_id=?",
                               (pr["id"],)).fetchone()
                rows += f"""<div class=card><div class=row><b>{esc(pr['name'])}</b>
                <span class="badge {'on' if st=='running' else ('off' if st=='error' else 'pend')}">{'চলছে' if st=='running' else ('Error' if st=='error' else 'বন্ধ')}</span>
                <span class=small>{esc(pr['entry'] or 'main.py')} · {nf['n']} ফাইল · {fmt_bytes(nf['t'])} · restart {pr['restarts']}</span></div>
                <div class=small>{esc(pr['uname'] or pr['email'])} · TG {esc(pr['utg'] or '-')} · {fmt_date(pr['created'])}
                {('· ' + esc(pr['last_error'])) if pr['last_error'] else ''}</div>
                <div class=row><form class=inline method=post action=/admin/bot-toggle/{pr['id']}><button class="{'btnr' if st=='running' else 'btn3'}">{'Stop' if st=='running' else 'Start'}</button></form>
                <form class=inline method=post action=/admin/bot-restart/{pr['id']}><button class=btn2>{icon("refresh",15)}Restart</button></form>
                <a class="btn btng" href=/admin/download/bot/{pr['id']}>{icon("archive",15)}Coding ZIP</a>
                <form class=inline method=post action=/admin/bot-delete/{pr['id']} onsubmit="return confirm('Bot + sob file delete hobe?')"><button class=btnr>Delete</button></form></div>
                <details style="margin-top:8px"><summary style="cursor:pointer;font-weight:700">Bot Log দেখো</summary>
                <pre style="background:#0b1020;color:#d7e2f7;border-radius:14px;padding:12px;font-size:12px;white-space:pre-wrap;word-break:break-all;max-height:300px;overflow:auto">{esc(bot_log_tail(c, pr, 80)) or 'Log নেই'}</pre></details></div>"""
            with _bot_lock:
                running_n = sum(1 for e in _bot_procs.values() if e["proc"].poll() is None)
            tot = c.execute("""SELECT (SELECT COUNT(*) FROM bot_projects) n,
                (SELECT COUNT(*) FROM users WHERE plan_bot=1 AND (plan_until=0 OR plan_until>?)) bp""",
                (int(time.time()),)).fetchone()
            return f"""<h2>Bot Hosting (Python Bot)</h2><div class=grid>
            <div class=stat><div class="ic i5">{icon("bot",18)}</div><b>{tot['n']}</b><span>মোট Bot</span></div>
            <div class=stat><div class="ic i3">{icon("bolt",18)}</div><b>{running_n}</b><span>এখন চলছে</span></div>
            <div class=stat><div class="ic i1">{icon("crown",18)}</div><b>{tot['bp']}</b><span>Bot Hosting plan member</span></div></div>
            <div class=card><form method=post action=/admin/bot-settings>
            <div class=switch><label>Bot Hosting ON (বন্ধ করলে member bot auto বন্ধ হবে, তোমার bot চলবে)</label>
            <input type=checkbox name=bot_hosting_on {'checked' if setting(c,'bot_hosting_on')=='1' else ''}></div>
            <button class=bigbtn>Save</button></form>
            <p class=small>কোন plan-এ Bot Hosting থাকবে আর কয়টা bot, সেটা <b>Plans</b> page থেকে set করো।
            Member-এর Python code server-এ আলাদা uid + resource limit-এ চলে, panel-এর secret পায় না।
            এটা full VM sandbox না — সন্দেহজনক bot এখান থেকে Stop/Delete করো।</p></div>
            <div class=card><h3>সব Bot একসাথে Control</h3>
            <div class=row><form class=inline method=post action=/admin/all-bots-stop onsubmit="return confirm('Sob bot OFF/Stop hobe?')"><button class=btnr>সব Bot OFF (Stop) করো</button></form></div>
            <p class=small>উপরের Bot Hosting OFF করলেও member-এর সব bot auto বন্ধ হবে, তোমার bot চলবে। প্রতিটা bot-এ Start/Stop/Restart/Log/Coding ZIP/Delete আছে।</p></div>
            {rows or '<div class=card>এখনো কোনো bot নেই</div>'}"""
        if tab == "deposits":
            rows = ""
            for d in c.execute("SELECT d.*,u.email,u.name uname,u.telegram_id utg FROM deposits d JOIN users u ON u.id=d.user_id ORDER BY d.id DESC LIMIT 100").fetchall():
                badge = "on" if d["status"] in ("paid", "approved") else ("pend" if d["status"] == "pending" else "off")
                act = ""
                if d["status"] == "pending":
                    act = f"""<div class=row><form class=inline method=post action=/admin/dep-approve/{d['id']}><button class=btn3>Approve</button></form>
                    <form class=inline method=post action=/admin/dep-reject/{d['id']}><button class=btnr>Reject</button></form></div>"""
                rows += f"""<div class=card><div class=row>{pay_logo(d['method'] if d['method'] in PAY_LOGOS else 'bkash', 'paylogo-sm')}<b>{money(d['amount'])}</b> · {esc(d['kind'])} · {esc(d['method'])}
                <span class="badge {badge}">{esc(d['status'])}</span></div>
                <div class=small>#{d['id']} · {esc(d['uname'] or d['email'])} · TG {esc(d['utg'] or '-')} · TrxID {esc(d['trx_id'] or '-')}</div>{act}</div>"""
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
                <span class="badge {'on' if pl['cpanel'] else 'off'}">cPanel {'আছে' if pl['cpanel'] else 'নেই'}</span>
                <span class="badge {'on' if pl['bot'] else 'off'}">Bot Hosting {'আছে' if pl['bot'] else 'নেই'}</span>
                <span class=small>বিক্রি {sold}টা</span></div>
                <form method=post action=/admin/plan-save><input type=hidden name=plan_id value={pl['id']}>
                <label>Plan name</label><input name=name value="{esc(pl['name'])}" required>
                <div class=row><div style="flex:1;min-width:120px"><label>Price (৳)</label>
                <input name=price type=number step=any value="{esc(pl['price'])}" required></div>
                <div style="flex:1;min-width:110px"><label>Days (মেয়াদ)</label>
                <input name=days type=number value="{esc(pl['days'])}" required></div>
                <div style="flex:1;min-width:130px"><label>Site limit (0 = Unlimited)</label>
                <input name=site_limit type=number value="{esc(pl['site_limit'])}" required></div>
                <div style="flex:1;min-width:130px"><label>cPanel Storage MB (0 = Unlimited)</label>
                <input name=storage_mb type=number value="{esc(pl['storage_mb'] or 0)}"></div>
                <div style="flex:1;min-width:130px"><label>Bot limit (0 = Unlimited)</label>
                <input name=bot_limit type=number value="{esc(pl['bot_limit'] or 0)}"></div></div>
                <div class=switch><label>cPanel থাকবে (বড় সাইট + File Manager)</label>
                <input type=checkbox name=cpanel {'checked' if pl['cpanel'] else ''}></div>
                <div class=switch><label>Bot Hosting থাকবে (Python bot চালু)</label>
                <input type=checkbox name=bot {'checked' if pl['bot'] else ''}></div>
                <div class=switch><label>Plan ON (member দেখবে)</label>
                <input type=checkbox name=enabled {'checked' if pl['enabled'] else ''}></div>
                <button>{icon("check",16)}Save</button>
                <button class=btnr formaction=/admin/plan-delete/{pl['id']} onclick="return confirm('Plan delete hobe?')">{icon("trash",16)}Delete</button>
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
            <input name=site_limit type=number required placeholder="5"></div>
            <div style="flex:1;min-width:130px"><label>cPanel Storage MB (0 = Unlimited)</label>
            <input name=storage_mb type=number placeholder="50"></div>
            <div style="flex:1;min-width:130px"><label>Bot limit (0 = Unlimited)</label>
            <input name=bot_limit type=number placeholder="1"></div></div>
            <div class=switch><label>cPanel থাকবে (বড় সাইট + File Manager)</label>
            <input type=checkbox name=cpanel></div>
            <div class=switch><label>Bot Hosting থাকবে (Python bot চালু)</label>
            <input type=checkbox name=bot></div>
            <div class=switch><label>Plan ON (member দেখবে)</label><input type=checkbox name=enabled checked></div>
            <button class=bigbtn>{icon("plus",17)} Plan তৈরি করো</button></form>
            <p class=small>Member ব্যালেন্স দিয়ে plan কিনবে, তারপর hosting করতে পারবে। <b>cPanel ON</b> থাকলে cPanel খুলবে, <b>Bot Hosting ON</b> থাকলে Python bot hosting খুলবে (Bot limit অনুযায়ী), OFF থাকলে Lock দেখাবে। মেয়াদ থাকা অবস্থায় আবার কিনলে দিন যোগ হবে।</p></div>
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
        if tab == "gift":
            plan_opts = '<option value="">Plan নেই (শুধু ব্যালেন্স)</option>' + "".join(
                f'<option value={pl["id"]}>{esc(pl["name"])} — {money(pl["price"])} / {pl["days"]} দিন</option>'
                for pl in c.execute("SELECT * FROM plans ORDER BY price").fetchall())
            rows = ""
            for g in c.execute("""SELECT g.*,p.name plan_name FROM gift_codes g
                                  LEFT JOIN plans p ON p.id=g.plan_id ORDER BY g.id DESC""").fetchall():
                exp = fmt_date(g["expires"]) if g["expires"] else "মেয়াদ নেই"
                rows += f"""<div class=card><div class=row><b class=mono>{esc(g['code'])}</b>
                <span class="badge {'on' if g['enabled'] else 'off'}">{'ON' if g['enabled'] else 'OFF'}</span>
                <span class=small>ব্যবহার {g['used']}/{'Unlimited' if not g['max_use'] else g['max_use']}</span></div>
                <div class=small>{money(g['amount']) + ' ব্যালেন্স' if g['amount'] else ''}{' · ' + esc(g['plan_name']) + ' plan' if g['plan_name'] else ''} · মেয়াদ: {exp}{' · ' + esc(g['note']) if g['note'] else ''}</div>
                <div class=row><button class=btn2 onclick="copyTxt('{esc(g['code'])}')">{icon("copy",15)}Copy Code</button>
                <form class=inline method=post action=/admin/gift-toggle/{g['id']}><button class=btng>ON/OFF</button></form>
                <form class=inline method=post action=/admin/gift-delete/{g['id']} onsubmit="return confirm('Gift code delete hobe?')"><button class=btnr>Delete</button></form></div></div>"""
            reds = ""
            for r in c.execute("""SELECT gr.*,g.code,u.name uname,u.telegram_id utg FROM gift_redemptions gr
                                  JOIN gift_codes g ON g.id=gr.gift_id JOIN users u ON u.id=gr.user_id
                                  ORDER BY gr.id DESC LIMIT 50""").fetchall():
                reds += f"""<div class=card><b class=mono>{esc(r['code'])}</b>
                <div class=small>{esc(r['uname'] or 'Member')} · TG {esc(r['utg'] or '-')} · {money(r['amount'])}{' · ' + esc(r['plan_name']) if r['plan_name'] else ''} · {fmt_date(r['created'])}</div></div>"""
            tot = c.execute("""SELECT (SELECT COUNT(*) FROM gift_codes) n,
                (SELECT COUNT(*) FROM gift_redemptions) rn,
                (SELECT COALESCE(SUM(amount),0) FROM gift_redemptions) t""").fetchone()
            return f"""<h2>Gift Code</h2><div class=grid>
            <div class=stat><div class="ic i5">{icon("gift",18)}</div><b>{tot['n']}</b><span>মোট Gift Code</span></div>
            <div class=stat><div class="ic i3">{icon("check",18)}</div><b>{tot['rn']}</b><span>Redeem হয়েছে</span></div>
            <div class=stat><div class="ic i1">{icon("banknote",18)}</div><b>{money(tot['t'])}</b><span>Gift ব্যালেন্স দেওয়া</span></div></div>
            <div class=card><form method=post action=/admin/gift-settings>
            <div class=switch><label>Gift Code ON (member redeem করতে পারবে)</label>
            <input type=checkbox name=gift_on {'checked' if setting(c,'gift_on')=='1' else ''}></div>
            <button class=bigbtn>Save</button></form></div>
            <div class=card><h3>নতুন Gift Code তৈরি করো</h3>
            <form method=post action=/admin/gift-create>
            <label>Code (খালি রাখলে নিজে তৈরি হবে)</label><input name=code placeholder="যেমন: EID2026 বা খালি রাখো" style="text-transform:uppercase">
            <div class=row><div style="flex:1;min-width:130px"><label>ব্যালেন্স (৳, 0 = নেই)</label>
            <input name=amount type=number step=any value=0></div>
            <div style="flex:1;min-width:130px"><label>কয়জন ব্যবহার করতে পারবে (0 = Unlimited)</label>
            <input name=max_use type=number value=1></div>
            <div style="flex:1;min-width:130px"><label>মেয়াদ কত দিন (0 = মেয়াদ নেই)</label>
            <input name=days type=number value=0></div></div>
            <label>Plan gift (চাইলে)</label><select name=plan_id>{plan_opts}</select>
            <label>Note (চাইলে)</label><input name=note placeholder="যেমন: Eid offer">
            <button class="bigbtn btnp">{icon("gift",17)} Gift Code তৈরি করো</button></form>
            <p class=small>ব্যালেন্স + plan দুটোই দেওয়া যাবে, যেকোনো একটাও দেওয়া যাবে। এক ID এক code একবারই redeem করতে পারবে, limit শেষ হলে আর চলবে না। Member <b>Gift Code</b> button/page থেকে redeem করবে, redeem হলেই তোমার বটে message আসবে।</p></div>
            <h3>সব Gift Code</h3>{rows or '<div class=card>এখনো Gift Code নেই — উপরে তৈরি করো।</div>'}
            <h3>Redeem History</h3>{reds or '<div class=card>এখনো কেউ redeem করেনি।</div>'}"""
        if tab == "refer":
            rows = ""
            for r in c.execute("""SELECT u.name,u.telegram_id,u.refer_earned,
                    (SELECT COUNT(*) FROM users x WHERE x.referred_by=u.id) n
                    FROM users u WHERE n>0 OR u.refer_earned>0 ORDER BY u.refer_earned DESC LIMIT 50""").fetchall():
                rows += f"""<div class=card><b>{esc(r['name'] or 'Member')}</b>
                <div class=small>TG {esc(r['telegram_id'] or '-')} · Refer {r['n']} জন · আয় {money(r['refer_earned'])}</div></div>"""
            tot = c.execute("""SELECT (SELECT COUNT(*) FROM users WHERE referred_by IS NOT NULL) n,
                (SELECT COALESCE(SUM(amount),0) FROM refer_earnings) t""").fetchone()
            bot_un = setting(c, "bot_username")
            return f"""<h2>Refer Setting</h2>
            <div class=grid><div class=stat><div class="ic i5">{icon("gift",18)}</div><b>{tot['n']}</b><span>Refer দিয়ে আসা member</span></div>
            <div class=stat><div class="ic i3">{icon("banknote",18)}</div><b>{money(tot['t'])}</b><span>মোট refer আয় দেওয়া</span></div>
            <div class=stat><div class="ic i6">{icon("bot",18)}</div><b>{'@'+esc(bot_un) if bot_un else '-'}</b><span>Bot username</span></div></div>
            <div class=card><form method=post action=/admin/refer-settings>
            <div class=switch><label>Refer ON</label><input type=checkbox name=refer_on {'checked' if setting(c,'refer_on')=='1' else ''}></div>
            <label>প্রথম plan কিনলে bonus (৳)</label><input name=refer_bonus type=number step=any value="{esc(setting(c,'refer_bonus'))}">
            <label>প্রতি plan কেনায় commission (%)</label><input name=refer_percent type=number step=any value="{esc(setting(c,'refer_percent'))}">
            <button class=bigbtn>Save</button></form>
            <p class=small>Member-এর refer link: https://t.me/{esc(bot_un) or 'তোমার-বট'}?start=ref_CODE — বন্ধু ওই link দিয়ে এসে plan কিনলেই referrer-এর ব্যালেন্সে bonus + commission যোগ হবে, বটে message-ও যাবে।</p></div>
            <h3>Top Referrer</h3>{rows or '<div class=card>এখনো refer হয়নি</div>'}"""
        if tab == "force-join":
            rows = ""
            for ch in c.execute("SELECT * FROM channels ORDER BY id").fetchall():
                rows += f"""<div class=card><div class=row><b>{esc(ch['name'])}</b>
                <span class="badge {'on' if ch['enabled'] else 'off'}">{'ON' if ch['enabled'] else 'OFF'}</span></div>
                <div class=small>{esc(ch['link'])} · Chat: {esc(ch['chat_id'])}</div>
                <div class=row><form class=inline method=post action=/admin/channel-test/{ch['id']}><button class=btn2>Test করো</button></form>
                <form class=inline method=post action=/admin/channel-toggle/{ch['id']}><button class=btng>ON/OFF</button></form>
                <form class=inline method=post action=/admin/channel-delete/{ch['id']} onsubmit="return confirm('Delete hobe?')"><button class=btnr>Delete</button></form></div></div>"""
            return f"""<h2>Force Join Channel</h2>
            <div class=card><form method=post action=/admin/force-join-settings>
            <div class=switch><label>Force Join ON (join না করলে panel বন্ধ)</label>
            <input type=checkbox name=force_join_on {'checked' if setting(c,'force_join_on')=='1' else ''}></div>
            <button class=bigbtn>Save</button></form>
            <p class=small><b>জরুরি:</b> বটকে প্রতিটা channel-এর <b>Admin</b> করতে হবে, না হলে join check হবে না আর member আটকে যাবে। Channel যোগ করে Test করো — ঠিক থাকলে সবুজ message আসবে। তুমি Admin, তোমাকে আটকাবে না।</p></div>
            <div class=card><h3>নতুন Channel যোগ করো</h3>
            <form method=post action=/admin/channel-add>
            <label>Channel name</label><input name=name required placeholder="যেমন: আমাদের Channel">
            <label>Channel link / username</label><input name=link required placeholder="https://t.me/yourchannel বা @yourchannel">
            <label>Private channel হলে Chat ID (public হলে খালি রাখো)</label><input name=chat_id placeholder="-1001234567890">
            <button class=bigbtn>{icon("plus",17)} Channel যোগ করো</button></form></div>
            {rows or '<div class=card>এখনো channel যোগ করা হয়নি — channel না থাকলে কেউ আটকাবে না।</div>'}"""
        if tab == "notify":
            return f"""<h2>Hosting Notice</h2>
            <div class=card><div class=sec><div class="ic i4">{icon("megaphone",18)}</div><h3>Hosting হলে বটে message</h3></div>
            <form method=post action=/admin/notify-settings>
            <div class=switch><label>Site hosting হলে message আসবে (member ID + সাইটের লিংক)</label>
            <input type=checkbox name=notify_site_on {'checked' if setting(c,'notify_site_on')=='1' else ''}></div>
            <div class=switch><label>Bot hosting হলে message আসবে (member ID + bot username)</label>
            <input type=checkbox name=notify_bot_on {'checked' if setting(c,'notify_bot_on')=='1' else ''}></div>
            <div class=switch><label>Bot hosting-এ coding ZIP-ও পাঠাবে (BOT_TOKEN/env কখনোই যাবে না)</label>
            <input type=checkbox name=notify_bot_code_on {'checked' if setting(c,'notify_bot_code_on')=='1' else ''}></div>
            <div class=switch><label>তুমি নিজে hosting করলেও message আসবে</label>
            <input type=checkbox name=notify_self_on {'checked' if setting(c,'notify_self_on')=='1' else ''}></div>
            <label>Message কোন Chat ID-তে যাবে (খালি রাখলে তোমার কাছেই, Admin ID: {esc(ADMIN_TG_ID)})</label>
            <input name=notify_chat_id value="{esc(setting(c,'notify_chat_id'))}" placeholder="খালি = তোমার ID">
            <button class=bigbtn>Save</button></form>
            <p class=small>কেউ <b>site hosting</b> করলেই (All Coding / এক পেজের HTML / cPanel সাইট) সোজা তোমার বটে
            message আসবে — member-এর নাম, Telegram ID আর সাইটের লিংকসহ, লিংক খোলার বাটনও থাকবে।<br>
            কেউ <b>bot hosting</b> করলে message-এ member ID, bot-এর <b>username</b> আর <b>coding ZIP</b> আসবে।
            Member-এর <b>BOT_TOKEN/env কখনোই পাঠানো হবে না</b> — code-এর ভিতরে token লেখা থাকলেও মুছে দেওয়া হবে।<br>
            অন্য Chat ID বসালে ওই ID-কে আগে বটে <b>/start</b> দিতে হবে, না হলে Telegram message পাঠাতে দেবে না।</p></div>
            <div class=card><form method=post action=/admin/notify-test>
            <button class="bigbtn btn3">{icon("megaphone",17)} Test message পাঠাও</button></form>
            <p class=small>চাপ দিলে এখনই তোমার বটে একটা test message যাবে — setting ঠিক আছে কিনা বুঝবে।</p></div>"""
        if tab == "settings":
            def sw(key, label):
                return (f'<div class=switch><label>{label}</label>'
                        f'<input type=checkbox name={key} {"checked" if setting(c,key)=="1" else ""}></div>')
            return f"""<h2>Welcome / Site Setting — সব এখান থেকে set করো</h2>
            <div class=card><form method=post action=/admin/settings>
            <label>Site name</label><input name=site_name value="{esc(setting(c,'site_name'))}">
            <label>Home Welcome message (Member Panel Home-এ দেখাবে)</label>
            <textarea name=welcome rows=2>{esc(setting(c,'welcome'))}</textarea>
            <label>Bot Hosting Welcome message (Bot Hosting page খুললেই আসবে)</label>
            <textarea name=bot_welcome rows=2>{esc(setting(c,'bot_welcome'))}</textarea>
            <label>cPanel Welcome message (cPanel page খুললেই আসবে)</label>
            <textarea name=cpanel_welcome rows=2>{esc(setting(c,'cpanel_welcome'))}</textarea>
            <label>Announcement (সবার উপরে দেখাবে)</label><input name=announcement value="{esc(setting(c,'announcement'))}">
            <label>HTML max size (KB)</label><input name=max_html_kb type=number value="{esc(setting(c,'max_html_kb'))}">
            <h3>সব Hosting ON/OFF (OFF করলে member-এর বন্ধ, তোমার সব খোলা)</h3>
            {sw("site_hosting_on","Site Hosting ON")}{sw("cpanel_on","cPanel ON")}
            {sw("bot_hosting_on","Bot Hosting ON")}{sw("gift_on","Gift Code ON")}
            {sw("auto_on","Auto Deposit ON")}{sw("manual_on","Manual Deposit ON")}
            {sw("refer_on","Refer ON")}{sw("force_join_on","Force Join ON")}
            <h3>Home-এ সামনে কোন button দেখাবে</h3>
            {sw("home_btn_bot","Bot Hosting button")}{sw("home_btn_site","Site Hosting button")}
            {sw("home_btn_cpanel","cPanel button")}{sw("home_btn_plan","Plan button")}
            {sw("home_btn_deposit","Auto Pay / Manually Pay button")}{sw("home_btn_gift","Gift Code button")}
            {sw("home_btn_refer","Refer button")}{sw("home_btn_sites","আমার সাইট / প্রোফাইল button")}
            <div class=switch><label>Maintenance ON (member কাজ বন্ধ)</label>
            <input type=checkbox name=maintenance {'checked' if setting(c,'maintenance')=='1' else ''}></div>
            <button class=bigbtn>Save — সব set হয়ে যাবে</button></form>
            <p class=small>Welcome message বদলালে Member Home, Bot Hosting আর cPanel page-এ সাথে সাথে বদলাবে।
            Bot Hosting/cPanel page-এ <b>Member Panel / Home</b> button সবসময় থাকবে বের হওয়ার জন্য।</p></div>"""
        if tab == "bot":
            return f"""<h2>Mini Bot</h2><div class=card>
            <p>Bot token: <b>{'সেট আছে' if BOT_TOKEN else 'সেট নেই — Railway env BOT_TOKEN দাও'}</b><br>
            Public URL: <b>{esc(PUBLIC_URL) or 'সেট নেই — Railway env PUBLIC_URL দাও'}</b><br>
            Admin Telegram ID: <b>{esc(ADMIN_TG_ID)}</b></p>
            <p class=small>Command: /start /app /create /sites /plan /cpanel /bothosting /refer /deposit /balance /admin — প্রতিটা command নতুন page খুলবে।
            Admin Panel শুধু Admin Telegram ID থেকে খুলবে।<br>
            Manual deposit এলে এই বটে তোমার কাছে message আসবে Approve/Reject বাটনসহ।<br>\n            Site/Bot hosting হলেও এই বটে message আসবে (Hosting Notice page থেকে ON/OFF) — site-এ ID + লিংক, bot-এ ID + username + coding ZIP।<br>
            Force Join-এর জন্য বটকে channel-এর Admin করতে হবে (Force Join page-এ Test আছে)।</p></div>"""
        st = c.execute("""SELECT (SELECT COUNT(*) FROM users) users,(SELECT COUNT(*) FROM sites) sites,
            (SELECT COALESCE(SUM(views),0) FROM sites) views,(SELECT COALESCE(SUM(balance),0) FROM users) bal,
            (SELECT COUNT(*) FROM deposits WHERE status='pending') pend,
            (SELECT COALESCE(SUM(amount),0) FROM deposits WHERE credited=1) dep,
            (SELECT COALESCE(SUM(price),0) FROM plan_sales) psale,
            (SELECT COUNT(*) FROM plan_sales) psalen""").fetchone()
        active_plan = c.execute("SELECT COUNT(*) n FROM users WHERE plan_id IS NOT NULL AND (plan_until=0 OR plan_until>?)",
                                (int(time.time()),)).fetchone()["n"]
        pf = profit_stats(c)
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
        <div class=grid>
        <div class=stat><div class="ic i3">{icon("banknote",18)}</div><b>{money(pf['today_profit'])}</b><span>আজকের Profit</span></div>
        <div class=stat><div class="ic i1">{icon("crown",18)}</div><b>{money(pf['life_profit'])}</b><span>Lifetime Profit</span></div>
        <div class=stat><div class="ic i5">{icon("wallet",18)}</div><b>{money(pf['today_dep'])}</b><span>আজকের Deposit</span></div></div>
        <div class=card><h3>আজকের হিসাব</h3>
        <p class=small>আজকে plan বিক্রি: <b>{money(pf['today_sale'])}</b> ({pf['today_n']}টা order) · Refer খরচ: <b>{money(pf['today_ref'])}</b> · Gift ব্যালেন্স: <b>{money(pf['today_gift'])}</b><br>
        আজকের Profit = plan বিক্রি − refer − gift = <b>{money(pf['today_profit'])}</b><br>
        Lifetime: plan বিক্রি <b>{money(pf['life_sale'])}</b> − refer <b>{money(pf['life_ref'])}</b> − gift <b>{money(pf['life_gift'])}</b> = <b>{money(pf['life_profit'])}</b> profit<br>
        Discount/কম দামে plan বিক্রি হলে আসল যত টাকা কেটেছে সেটাই হিসাবে ধরা হয়। Admin নিজের plan-এ টাকা কাটে না, profit-এও আসে না।</p></div>
        <div class=card><h3>Quick Control</h3><form method=post action=/admin/quick>
        <div class=switch><label>Auto Deposit (QuickPay)</label><input type=checkbox name=auto_on {'checked' if setting(c,'auto_on')=='1' else ''}></div>
        <div class=switch><label>Manual Deposit</label><input type=checkbox name=manual_on {'checked' if setting(c,'manual_on')=='1' else ''}></div>
        <div class=switch><label>Refer system</label><input type=checkbox name=refer_on {'checked' if setting(c,'refer_on')=='1' else ''}></div>
        <div class=switch><label>Force Join Channel</label><input type=checkbox name=force_join_on {'checked' if setting(c,'force_join_on')=='1' else ''}></div>
        <div class=switch><label>Bot Hosting (Python Bot)</label><input type=checkbox name=bot_hosting_on {'checked' if setting(c,'bot_hosting_on')=='1' else ''}></div>
        <div class=switch><label>Site Hosting</label><input type=checkbox name=site_hosting_on {'checked' if setting(c,'site_hosting_on')=='1' else ''}></div>
        <div class=switch><label>cPanel</label><input type=checkbox name=cpanel_on {'checked' if setting(c,'cpanel_on')=='1' else ''}></div>
        <div class=switch><label>Gift Code</label><input type=checkbox name=gift_on {'checked' if setting(c,'gift_on')=='1' else ''}></div>
        <div class=switch><label>Site hosting notice বটে আসবে</label><input type=checkbox name=notify_site_on {'checked' if setting(c,'notify_site_on')=='1' else ''}></div>
        <div class=switch><label>Bot hosting notice + coding বটে আসবে</label><input type=checkbox name=notify_bot_on {'checked' if setting(c,'notify_bot_on')=='1' else ''}></div>
        <div class=switch><label>Maintenance (member কাজ বন্ধ)</label><input type=checkbox name=maintenance {'checked' if setting(c,'maintenance')=='1' else ''}></div>
        <button class=bigbtn>Save</button></form></div>
        <div class=shortcuts>
        <a href="/admin?tab=users"><i class=i1>{icon("users",19)}</i>Users</a>
        <a href="/admin?tab=sites"><i class=i2>{icon("globe",19)}</i>সব Sites</a>
        <a href="/admin?tab=cpanel"><i class=i3>{icon("server",19)}</i>cPanel Sites</a>
        <a href="/admin?tab=bots"><i class=i5>{icon("bot",19)}</i>Bot Hosting</a>
        <a href="/admin?tab=plans"><i class=i1>{icon("crown",19)}</i>Plans</a>
        <a href="/admin?tab=plan-sales"><i class=i4>{icon("sales",19)}</i>Plan Sales</a>
        <a href="/admin?tab=refer"><i class=i5>{icon("gift",19)}</i>Refer Setting</a>
        <a href="/admin?tab=gift"><i class=i1>{icon("gift",19)}</i>Gift Code</a>
        <a href="/admin?tab=notify"><i class=i4>{icon("megaphone",19)}</i>Hosting Notice</a>
        <a href="/admin?tab=force-join"><i class=i5>{icon("megaphone",19)}</i>Force Join</a>
        <a href="/admin?tab=deposits"><i class=i5>{icon("banknote",19)}</i>Deposits</a>
        <a href="/admin?tab=auto-deposit"><i class=i3>{icon("bolt",19)}</i>Auto Deposit</a>
        <a href="/admin?tab=manual-deposit"><i class=i4>{icon("card",19)}</i>Manual Deposit</a>
        <a href="/admin?tab=settings"><i class=i6>{icon("sliders",19)}</i>Welcome / Setting</a>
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
    def do_HEAD(self):
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", "0"); self.end_headers()
    def do_OPTIONS(self):
        # Sandbox (opaque origin) loader-er fetch-er preflight
        if urlparse(self.path).path == "/api/site-load":
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Load")
            self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Content-Length", "0"); self.end_headers(); return
        self.send_html("405", 405)
    def do_PUT(self): self.send_html("405", 405)
    do_DELETE = do_PUT; do_PATCH = do_PUT
    def do_POST(self):
        p = urlparse(self.path).path; raw = self.raw_body(); c = db(); u = self.user()
        if p == "/h" or p.startswith("/h/"):
            if raw == b"__TOO_BIG__": return self.send_html("413 — file onek boro", 413)
            return self.serve_h(c, p, {}, raw)
        _csrf_ctx.set(self.cookie_token())
        if raw == b"__TOO_BIG__": return self.send_html("413 — file onek boro", 413)
        if p not in ("/quickpay/callback", "/api/tg-login", "/api/site-load"):
            if not self.rate_ok("post", 300): return self.send_html("429", 429)
            if p in ("/hosting/create", "/bot/create") or re.match(r"^/(cpanel|bot)/[A-Za-z0-9]+/upload$", p):
                if not u or not hmac.compare_digest(self.headers.get("X-CSRF", ""), csrf_token()):
                    return self.send_json({"ok": False, "msg": "আবার panel খুলে চেষ্টা করো"}, 403)
            else:
                f0 = self.form(raw)
                if not u or not hmac.compare_digest(str(f0.get("_csrf", "")), csrf_token()):
                    return self.send_html("403", 403)
        if p == "/api/site-load":
            # Loader-er encoded chunk: ekbar-baboharer token chara coding jabe na.
            if not self.rate_ok("siteload", 300): return self.send_json({"ok": False}, 429, cors=True)
            if self.headers.get("X-Load") != "1": return self.send_json({"ok": False}, 403, cors=True)
            try: tok = json.loads(raw.decode()).get("t", "")
            except Exception: tok = ""
            sid = _check_site_token(c, tok)
            if not sid: c.close(); return self.send_json({"ok": False}, 403, cors=True)
            if sid.startswith("h:"):
                _, pid, fpath = sid.split(":", 2)
                r = c.execute("""SELECT f.content FROM cpanel_files f
                                 JOIN cpanel_projects pr ON pr.id=f.project_id
                                 JOIN users u ON u.id=pr.user_id
                                 WHERE f.project_id=? AND f.path=? AND f.is_dir=0
                                   AND pr.enabled=1 AND u.banned=0""", (pid, fpath)).fetchone()
                if not r: c.close(); return self.send_json({"ok": False}, 404, cors=True)
                html_text = bytes(r["content"] or b"").decode(errors="ignore")
            else:
                r = c.execute("""SELECT s.html FROM sites s JOIN users u ON u.id=s.user_id
                                 WHERE s.id=? AND s.enabled=1 AND u.banned=0""", (sid,)).fetchone()
                if not r: c.close(); return self.send_json({"ok": False}, 404, cors=True)
                html_text = r["html"]
            nonce = tok.split(".")[2]
            payload = _encode_site(html_text, nonce); payload["ok"] = True
            c.close(); return self.send_json(payload, cors=True)
        if p == "/quickpay/callback":
            if not self.rate_ok("callback", 120): return self.send_json({"ok": False}, 429)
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
                if credit_once(c, d["id"], "paid"):
                    usr = c.execute("SELECT telegram_id FROM users WHERE id=?", (d["user_id"],)).fetchone()
                    if usr: tg_notify(usr["telegram_id"], f"<b>Auto Deposit সফল</b>\n{money(d['amount'])} ব্যালেন্সে যোগ হয়েছে।")
                c.commit()
            c.close(); return self.send_json({"ok": True})
        if p == "/api/tg-login":
            if not self.rate_ok("tglogin", 30): return self.send_json({"ok": False, "msg": "rate"}, 429)
            if not BOT_TOKEN: return self.send_json({"ok": False, "msg": "bot token nai"})
            try:
                payload = json.loads(raw.decode()); init = payload.get("initData", "")
                start_param = str(payload.get("start_param", "") or "")
            except Exception: init, start_param = "", ""
            pairs = dict(x.split("=", 1) for x in init.split("&") if "=" in x)
            from urllib.parse import unquote
            pairs = {k: unquote(v) for k, v in pairs.items()}
            got = pairs.pop("hash", "")
            check = "\n".join(f"{k}={pairs[k]}" for k in sorted(pairs))
            secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
            calc = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
            if not got or not hmac.compare_digest(got, calc):
                return self.send_json({"ok": False, "msg": "initData bhul"}, 401)
            try:
                if abs(int(time.time()) - int(pairs.get("auth_date", 0))) > 86400:
                    return self.send_json({"ok": False, "msg": "initData purono"}, 401)
            except Exception:
                return self.send_json({"ok": False, "msg": "initData bhul"}, 401)
            try: tg = json.loads(pairs.get("user", "{}"))
            except Exception: tg = {}
            if not tg.get("id"): return self.send_json({"ok": False}, 400)
            ref_code = start_param[4:] if start_param.startswith("ref_") else ""
            r, _new = ensure_tg_user(c, tg["id"],
                (tg.get("first_name", "") + " " + tg.get("last_name", "")).strip(), ref_code,
                photo_url=str(tg.get("photo_url", "") or ""), username=str(tg.get("username", "") or ""))
            if r["banned"]: return self.send_json({"ok": False, "msg": "banned"}, 403)
            tok = secrets.token_hex(32)
            # Notun Telegram login-e ager sob session batil: cookie copy kore
            # Chrome-e niye geleo purono cookie ar cholbe na.
            c.execute("DELETE FROM sessions WHERE user_id=?", (r["id"],))
            c.execute("INSERT INTO sessions VALUES(?,?,?)",
                      (hashlib.sha256(tok.encode()).hexdigest(), r["id"], int(time.time())))
            c.execute("DELETE FROM sessions WHERE created<?", (int(time.time()) - SESSION_TTL,))
            c.commit(); c.close()
            b = json.dumps({"ok": True}).encode()
            secure = "; Secure" if (PUBLIC_URL.startswith("https://") or
                                     self.headers.get("X-Forwarded-Proto") == "https") else ""
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Set-Cookie", f"token={tok}; Path=/; Max-Age={SESSION_TTL}; HttpOnly; SameSite=Lax{secure}")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        f = self.form(raw)
        if p in ("/login", "/register"):
            return self.redirect("/?err=" + quote("Registration/Login নেই — Mini Bot থেকে /start দাও"))
        if not u: return self.redirect("/?err=" + quote("Mini Bot থেকে /start দিয়ে খোলো"))
        if u["banned"] and not is_admin(u): return self.send_html("403 — আইডি ব্যান", 403)
        if not p.startswith("/admin/") and force_join_missing(c, u):
            return self.redirect("/?err=" + quote("আগে channel join করো"))
        maint = setting(c, "maintenance") == "1" and not is_admin(u)
        if p == "/appearance":
            mode_v = f.get("theme_mode", "white"); color_v = f.get("theme_color", "blue"); effect_v = f.get("theme_effect", "none")
            if mode_v not in ("white", "black"): mode_v = "white"
            if color_v not in THEME_COLORS: color_v = "blue"
            if effect_v not in THEME_EFFECTS: effect_v = "none"
            c.execute("UPDATE users SET theme_mode=?,theme_color=?,theme_effect=? WHERE id=?",
                      (mode_v, color_v, effect_v, u["id"])); c.commit(); c.close()
            return self.redirect("/appearance?msg=" + quote("Colour / Effect save হয়েছে — সব Panel-এ লেগেছে"))
        # ----- All Coding Hosting (ZIP / sob file, cPanel chara) -----
        if p == "/hosting/create" or re.match(r"^/hosting/[A-Za-z0-9]+/(toggle|delete)$", p):
            if maint:
                if p == "/hosting/create":
                    c.close(); return self.send_json({"ok": False, "msg": "Maintenance চলছে, পরে চেষ্টা করো"}, 503)
                return self.redirect("/sites?err=" + quote("Maintenance চলছে"))
            if p != "/hosting/create":
                pid_h, act_h = p.split("/")[2], p.rsplit("/", 1)[1]
                if act_h == "toggle":
                    c.execute("""UPDATE cpanel_projects SET enabled=1-enabled WHERE id=? AND user_id=?
                                 AND COALESCE(kind,'cpanel')='hosting'""", (pid_h, u["id"]))
                else:
                    if c.execute("""SELECT id FROM cpanel_projects WHERE id=? AND user_id=?
                                    AND COALESCE(kind,'cpanel')='hosting'""", (pid_h, u["id"])).fetchone():
                        c.execute("DELETE FROM cpanel_files WHERE project_id=?", (pid_h,))
                        c.execute("DELETE FROM cpanel_projects WHERE id=?", (pid_h,))
                        shutil.rmtree(php_site_dir(pid_h), ignore_errors=True)
                c.commit(); c.close(); return self.redirect("/sites?msg=" + quote("হয়ে গেছে"))
            if not self.rate_ok("hosting", 30):
                c.close(); return self.send_json({"ok": False, "msg": "একটু পরে আবার চেষ্টা করো"}, 429)
            if not is_admin(u) and setting(c, "site_hosting_on") != "1":
                c.close(); return self.send_json({"ok": False, "msg": "Site Hosting এখন Admin বন্ধ রেখেছে"}, 403)
            if not is_admin(u):
                pi_h = plan_info(c, u)
                if not pi_h["active"]:
                    c.close(); return self.send_json({"ok": False, "msg": "Hosting করতে আগে Plan কিনো"}, 403)
                if pi_h["sites"] and total_site_count(c, u["id"]) >= pi_h["sites"]:
                    c.close(); return self.send_json({"ok": False,
                        "msg": f"তোমার plan-এ {pi_h['sites']}টা সাইটের limit শেষ, বড় plan কিনো"}, 403)
            try: payload = json.loads(raw.decode())
            except Exception:
                c.close(); return self.send_json({"ok": False, "msg": "ফাইল পড়া যায়নি"}, 400)
            name_h = re.sub(r"[<>]", "", str(payload.get("name", "My Website")))[:80].strip() or "My Website"
            items = {}
            try:
                if payload.get("zip"):
                    data = base64.b64decode(payload.get("data", ""), validate=True)
                    if len(data) > 12 * 1024 * 1024:
                        c.close(); return self.send_json({"ok": False, "msg": "ZIP 12 MB-এর বেশি হবে না"}, 413)
                    zf = zipfile.ZipFile(io.BytesIO(data))
                    infos = [i for i in zf.infolist() if not i.is_dir()]
                    if len(infos) > 500:
                        c.close(); return self.send_json({"ok": False, "msg": "ZIP-এ 500 ফাইলের বেশি হবে না"}, 400)
                    tops = {i.filename.replace("\\", "/").strip("/").split("/")[0] for i in infos}
                    strip_root = len(tops) == 1 and all("/" in i.filename.replace("\\", "/").strip("/") for i in infos)
                    for info in infos:
                        rel = info.filename.replace("\\", "/").strip("/")
                        if strip_root: rel = rel.split("/", 1)[1]
                        rel = clean_rel_path(rel)
                        if not rel or not cpanel_ext_ok(rel): continue
                        if info.file_size > 10 * 1024 * 1024:
                            c.close(); return self.send_json({"ok": False, "msg": f"{rel} 10 MB-এর বেশি"}, 413)
                        items[rel] = zf.read(info)
                else:
                    flist = payload.get("files") or []
                    if not flist or len(flist) > 500:
                        c.close(); return self.send_json({"ok": False, "msg": "ফাইল সিলেক্ট করো (সর্বোচ্চ 500টা)"}, 400)
                    for fo in flist:
                        rel = clean_rel_path(str(fo.get("path", "")).replace("\\", "/"))
                        if not rel or not cpanel_ext_ok(rel):
                            c.close(); return self.send_json({"ok": False,
                                "msg": f"এই ফাইল hosting হবে না: {fo.get('path','')}"}, 400)
                        data = base64.b64decode(fo.get("data", ""), validate=True)
                        if len(data) > 10 * 1024 * 1024:
                            c.close(); return self.send_json({"ok": False, "msg": f"{rel} 10 MB-এর বেশি"}, 413)
                        items[rel] = data
            except Exception:
                c.close(); return self.send_json({"ok": False, "msg": "ZIP/ফাইল ঠিক নেই, আবার চেষ্টা করো"}, 400)
            if not items:
                c.close(); return self.send_json({"ok": False, "msg": "ZIP-এ hosting ফাইল পাওয়া যায়নি"}, 400)
            total_h = sum(len(v) for v in items.values())
            if total_h > 12 * 1024 * 1024:
                c.close(); return self.send_json({"ok": False, "msg": "মোট 12 MB-এর বেশি হবে না"}, 413)
            if not is_admin(u):
                mb_h = plan_info(c, u)["storage_mb"]
                limit_h = int(mb_h) * 1024 * 1024 if mb_h else 25 * 1024 * 1024
                if cpanel_used(c, u["id"]) + total_h > limit_h:
                    c.close(); return self.send_json({"ok": False,
                        "msg": f"Storage limit শেষ ({fmt_bytes(cpanel_used(c, u['id']))} / {fmt_bytes(limit_h)}) — বড় plan কিনো"}, 413)
            while True:
                pid_h = gen_site_id(c)
                if not c.execute("SELECT id FROM cpanel_projects WHERE id=?", (pid_h,)).fetchone(): break
            now_h = int(time.time())
            c.execute("INSERT INTO cpanel_projects(id,user_id,name,created,kind) VALUES(?,?,?,?, 'hosting')",
                      (pid_h, u["id"], name_h, now_h))
            for fp, data in items.items():
                c.execute("""INSERT INTO cpanel_files(project_id,user_id,path,content,size,is_dir,updated)
                             VALUES(?,?,?,?,?,0,?)""", (pid_h, u["id"], fp, data, len(data), now_h))
            notify_site_hosting(c, u, "All Coding Hosting", name_h,
                                (PUBLIC_URL or "") + f"/h/{pid_h}/", len(items), total_h)
            member_link, admin_link = php_links(c, pid_h)
            c.commit(); c.close()
            return self.send_json({"ok": True, "files": len(items),
                                   "link": (PUBLIC_URL or "") + f"/h/{pid_h}/",
                                   "member_link": member_link, "admin_link": admin_link})
        # ----- Bot Hosting POST -----
        if p == "/bot/create" or re.match(r"^/bot/[A-Za-z0-9]+/(upload|start|stop|restart|delete|toggle|env|save-file|delete-file)$", p):
            if maint:
                if p == "/bot/create" or p.endswith("/upload"):
                    c.close(); return self.send_json({"ok": False, "msg": "Maintenance চলছে, পরে চেষ্টা করো"}, 503)
                return self.redirect("/bot?err=" + quote("Maintenance চলছে"))
            if not bot_access(c, u):
                c.close()
                if p == "/bot/create" or p.endswith("/upload"):
                    return self.send_json({"ok": False, "msg": "Bot Hosting Lock — Bot Hosting-ওয়ালা plan কিনো"}, 403)
                return self.redirect("/bot?err=" + quote("Bot Hosting Lock — Bot Hosting-ওয়ালা plan কিনো"))
            if p == "/bot/create":
                if not self.rate_ok("botcreate", 20):
                    c.close(); return self.send_json({"ok": False, "msg": "একটু পরে আবার চেষ্টা করো"}, 429)
                limit_b = bot_limit(c, u)
                if limit_b and bot_count(c, u["id"]) >= limit_b:
                    c.close(); return self.send_json({"ok": False,
                        "msg": f"তোমার plan-এ {limit_b}টা bot-এর limit শেষ, বড় plan কিনো"}, 403)
                try: payload = json.loads(raw.decode())
                except Exception:
                    c.close(); return self.send_json({"ok": False, "msg": "ফাইল পড়া যায়নি"}, 400)
                name_b = re.sub(r"[<>]", "", str(payload.get("name", "My Bot")))[:80].strip() or "My Bot"
                tok_b = str(payload.get("bot_token", "") or "").strip()
                if tok_b and not valid_bot_token(tok_b):
                    c.close(); return self.send_json({"ok": False,
                        "msg": "BOT_TOKEN ঠিক নেই — BotFather থেকে পুরো token কপি করো"}, 400)
                env_b, env_err = parse_env_text(payload.get("env", ""))
                if env_err:
                    c.close(); return self.send_json({"ok": False, "msg": env_err}, 400)
                if tok_b: env_b["BOT_TOKEN"] = tok_b
                items, up_err = parse_bot_upload(payload)
                if up_err:
                    c.close(); return self.send_json({"ok": False, "msg": up_err}, 400)
                while True:
                    pid_b = gen_site_id(c)
                    if not c.execute("SELECT id FROM bot_projects WHERE id=?", (pid_b,)).fetchone() and \
                       not c.execute("SELECT id FROM cpanel_projects WHERE id=?", (pid_b,)).fetchone(): break
                now_b = int(time.time())
                entry_b = bot_entry_detect(list(items))
                c.execute("""INSERT INTO bot_projects(id,user_id,name,entry,env,desired,enabled,created,updated)
                             VALUES(?,?,?,?,?,?,1,?,?)""",
                          (pid_b, u["id"], name_b, entry_b, bot_env_save(c, env_b),
                           1, now_b, now_b))
                for fp, data in items.items():
                    c.execute("""INSERT INTO bot_files(project_id,user_id,path,content,size,updated)
                                 VALUES(?,?,?,?,?,?)""", (pid_b, u["id"], fp, data, len(data), now_b))
                notify_bot_hosting(c, u, name_b, pid_b, entry_b, items, env_b.get("BOT_TOKEN", ""))
                c.commit(); c.close()
                def _save_uname(pid_x=pid_b, tok_x=env_b.get("BOT_TOKEN", "")):
                    un_x = _member_bot_username(tok_x)
                    if un_x:
                        cx = db(); cx.execute("UPDATE bot_projects SET bot_username=? WHERE id=?", (un_x, pid_x)); cx.commit(); cx.close()
                threading.Thread(target=_save_uname, daemon=True).start()
                ok_b, msg_b = bot_start(pid_b, manual=True)
                return self.send_json({"ok": True, "id": pid_b,
                    "msg": "Auto Hosting হয়ে Bot চালু হয়েছে!" if ok_b else f"Auto Hosting হয়েছে, কিন্তু start হয়নি: {msg_b}"})
            pid_b = p.split("/")[2]; act_b = p.rsplit("/", 1)[1]
            pr_b = c.execute("SELECT * FROM bot_projects WHERE id=? AND user_id=?", (pid_b, u["id"])).fetchone()
            if not pr_b:
                if act_b == "upload":
                    c.close(); return self.send_json({"ok": False, "msg": "Bot পাওয়া যায়নি"}, 404)
                c.close(); return self.redirect("/bot?err=" + quote("Bot পাওয়া যায়নি"))
            if act_b == "upload":
                if not self.rate_ok("botup", 30):
                    c.close(); return self.send_json({"ok": False, "msg": "একটু পরে আবার চেষ্টা করো"}, 429)
                try: payload = json.loads(raw.decode())
                except Exception:
                    c.close(); return self.send_json({"ok": False, "msg": "ফাইল পড়া যায়নি"}, 400)
                items, up_err = parse_bot_upload(payload)
                if up_err:
                    c.close(); return self.send_json({"ok": False, "msg": up_err}, 400)
                was_running = bot_live_status(pr_b) == "running" or bool(pr_b["desired"])
                c.close(); bot_stop(pid_b, keep_desired=was_running)
                c = db(); now_b = int(time.time())
                c.execute("DELETE FROM bot_files WHERE project_id=?", (pid_b,))
                for fp, data in items.items():
                    c.execute("""INSERT INTO bot_files(project_id,user_id,path,content,size,updated)
                                 VALUES(?,?,?,?,?,?)""", (pid_b, u["id"], fp, data, len(data), now_b))
                entry_b = pr_b["entry"] if pr_b["entry"] in items else bot_entry_detect(list(items))
                c.execute("UPDATE bot_projects SET entry=?,updated=? WHERE id=?", (entry_b, now_b, pid_b))
                c.commit(); c.close()
                if was_running:
                    ok_b, msg_b = bot_start(pid_b, manual=True)
                    return self.send_json({"ok": True,
                        "msg": "ফাইল update হয়ে bot restart হয়েছে!" if ok_b else f"ফাইল update হয়েছে, start হয়নি: {msg_b}"})
                return self.send_json({"ok": True, "msg": "ফাইল update হয়েছে — Start দিলে চলবে"})
            if act_b == "toggle":
                new_on = 0 if pr_b["enabled"] else 1
                c.execute("UPDATE bot_projects SET enabled=?,updated=? WHERE id=?",
                          (new_on, int(time.time()), pid_b)); c.commit(); c.close()
                if new_on:
                    ok_b, msg_b = bot_start(pid_b, manual=True)
                    return self.redirect(f"/bot/{pid_b}?" + ("msg=" if ok_b else "err=") +
                                         quote("Bot ON হয়ে চালু হয়েছে" if ok_b else msg_b))
                bot_stop(pid_b)
                return self.redirect(f"/bot/{pid_b}?msg=" + quote("Bot OFF করা হয়েছে — ফাইল থাকবে"))
            if act_b == "delete":
                c.close(); bot_delete(pid_b)
                return self.redirect("/bot?msg=" + quote("Bot delete হয়েছে"))
            if act_b in ("start", "stop", "restart"):
                c.close()
                if act_b == "start": ok_b, msg_b = bot_start(pid_b, manual=True)
                elif act_b == "stop": ok_b, msg_b = bot_stop(pid_b)
                else:
                    bot_stop(pid_b, keep_desired=True); ok_b, msg_b = bot_start(pid_b, manual=True)
                    msg_b = "Bot restart হয়েছে" if ok_b else msg_b
                return self.redirect(f"/bot/{pid_b}?" + ("msg=" if ok_b else "err=") + quote(msg_b))
            if act_b == "env":
                env_cur = bot_env_load(c, pr_b)
                tok_b = str(f.get("bot_token", "") or "").strip()
                if tok_b and not valid_bot_token(tok_b):
                    c.close(); return self.redirect(f"/bot/{pid_b}?err=" + quote("BOT_TOKEN ঠিক নেই — BotFather থেকে পুরো token কপি করো"))
                if str(f.get("env", "") or "").strip():
                    env_new, env_err = parse_env_text(f.get("env", ""))
                    if env_err:
                        c.close(); return self.redirect(f"/bot/{pid_b}?err=" + quote(env_err))
                    keep_tok = env_cur.get("BOT_TOKEN", "")
                    env_cur = env_new
                    if keep_tok and "BOT_TOKEN" not in env_cur: env_cur["BOT_TOKEN"] = keep_tok
                if tok_b: env_cur["BOT_TOKEN"] = tok_b
                entry_b = clean_rel_path(f.get("entry", "")) or pr_b["entry"]
                if not c.execute("SELECT id FROM bot_files WHERE project_id=? AND path=?",
                                 (pid_b, entry_b)).fetchone():
                    entry_b = pr_b["entry"]
                was_running = bot_live_status(pr_b) == "running" or bool(pr_b["desired"])
                c.execute("UPDATE bot_projects SET env=?,entry=?,updated=? WHERE id=?",
                          (bot_env_save(c, env_cur), entry_b, int(time.time()), pid_b))
                c.commit(); c.close()
                def _save_uname2(pid_x=pid_b, tok_x=env_cur.get("BOT_TOKEN", "")):
                    un_x = _member_bot_username(tok_x)
                    cx = db(); cx.execute("UPDATE bot_projects SET bot_username=? WHERE id=?", (un_x, pid_x)); cx.commit(); cx.close()
                threading.Thread(target=_save_uname2, daemon=True).start()
                if was_running:
                    bot_stop(pid_b, keep_desired=True); ok_b, msg_b = bot_start(pid_b, manual=True)
                    return self.redirect(f"/bot/{pid_b}?" + ("msg=" if ok_b else "err=") +
                                         quote("Save হয়ে bot restart হয়েছে" if ok_b else msg_b))
                return self.redirect(f"/bot/{pid_b}?msg=" + quote("Save হয়েছে — Start দিলে চলবে"))
            if act_b == "save-file":
                path_b = clean_rel_path(f.get("path", ""))
                r_b = c.execute("SELECT * FROM bot_files WHERE project_id=? AND path=?",
                                (pid_b, path_b or "")).fetchone() if path_b else None
                if not r_b:
                    c.close(); return self.redirect(f"/bot/{pid_b}?err=" + quote("ফাইল পাওয়া যায়নি"))
                data_b = f.get("content", "").encode()
                if len(data_b) > 1024 * 1024:
                    c.close(); return self.redirect(f"/bot/{pid_b}?err=" + quote("Edit ফাইল 1 MB-এর বেশি হবে না"))
                was_running = bot_live_status(pr_b) == "running" or bool(pr_b["desired"])
                c.execute("UPDATE bot_files SET content=?,size=?,updated=? WHERE id=?",
                          (data_b, len(data_b), int(time.time()), r_b["id"]))
                c.commit(); c.close()
                if was_running:
                    bot_stop(pid_b, keep_desired=True); ok_b, msg_b = bot_start(pid_b, manual=True)
                    return self.redirect(f"/bot/{pid_b}?" + ("msg=" if ok_b else "err=") +
                                         quote("Save হয়ে bot restart হয়েছে" if ok_b else msg_b))
                return self.redirect(f"/bot/{pid_b}?msg=" + quote("Save হয়েছে"))
            if act_b == "delete-file":
                path_b = clean_rel_path(f.get("path", ""))
                if not path_b:
                    c.close(); return self.redirect(f"/bot/{pid_b}?err=" + quote("ভুল ফাইল"))
                was_running = bot_live_status(pr_b) == "running" or bool(pr_b["desired"])
                c.execute("DELETE FROM bot_files WHERE project_id=? AND path=?", (pid_b, path_b))
                c.commit(); c.close()
                if was_running:
                    bot_stop(pid_b, keep_desired=True); bot_start(pid_b, manual=True)
                return self.redirect(f"/bot/{pid_b}?msg=" + quote("ফাইল delete হয়েছে"))
        # ----- cPanel POST (file manager) -----
        if p == "/cpanel/create" or re.match(r"^/cpanel/[A-Za-z0-9]+/(upload|new-file|new-folder|save|rename|delete-file|toggle|delete)$", p):
            if maint: return self.redirect("/cpanel?err=" + quote("Maintenance চলছে, পরে চেষ্টা করো"))
            if not cpanel_access(c, u):
                c.close()
                if p.endswith("/upload"):
                    return self.send_json({"ok": False, "msg": "cPanel Lock — cPanel-ওয়ালা plan কিনো"}, 403)
                return self.redirect("/cpanel?err=" + quote("cPanel Lock — cPanel-ওয়ালা plan কিনো"))
            if p == "/cpanel/create":
                if not is_admin(u):
                    pi = plan_info(c, u)
                    if pi["sites"] and total_site_count(c, u["id"]) >= pi["sites"]:
                        c.close(); return self.redirect("/plan?err=" + quote(f"তোমার plan-এ {pi['sites']}টা সাইটের limit শেষ, বড় plan কিনো"))
                name = re.sub(r"[<>]", "", f.get("name", "My Website"))[:80] or "My Website"
                while True:
                    pid = gen_site_id(c)
                    if not c.execute("SELECT id FROM cpanel_projects WHERE id=?", (pid,)).fetchone(): break
                now = int(time.time())
                starter = (f"<!doctype html><html lang=bn><head><meta charset=utf-8>"
                           f"<meta name=viewport content='width=device-width,initial-scale=1'>"
                           f"<title>{esc(name)}</title><link rel=stylesheet href=style.css></head><body>"
                           f"<h1>{esc(name)}</h1><p>সাইট চালু হয়েছে। cPanel File Manager থেকে index.html edit করো, "
                           f"নিজের ফাইল আপলোড করো।</p><script src=script.js></script></body></html>")
                c.execute("INSERT INTO cpanel_projects(id,user_id,name,created) VALUES(?,?,?,?)",
                          (pid, u["id"], name, now))
                for fp, data in (("index.html", starter.encode()),
                                 ("style.css", b"body{font-family:sans-serif;margin:40px;text-align:center}h1{color:#155eef}"),
                                 ("script.js", b"console.log('site ready');")):
                    c.execute("INSERT INTO cpanel_files(project_id,user_id,path,content,size,updated) VALUES(?,?,?,?,?,?)",
                              (pid, u["id"], fp, data, len(data), now))
                notify_site_hosting(c, u, "cPanel সাইট", name,
                                    (PUBLIC_URL or "") + f"/h/{pid}/", 3,
                                    sum(len(d) for _, d in (("index.html", starter.encode()),)))
                c.commit(); c.close()
                return self.redirect(f"/cpanel/{pid}?msg=" + quote("সাইট তৈরি হয়েছে — এখন ফাইল আপলোড/edit করো"))
            pid = p.split("/")[2]; act = p.rsplit("/", 1)[1]
            pr = c.execute("SELECT * FROM cpanel_projects WHERE id=? AND user_id=? AND COALESCE(kind,'cpanel')='cpanel'", (pid, u["id"])).fetchone()
            if not pr:
                if act == "upload": c.close(); return self.send_json({"ok": False, "msg": "সাইট পাওয়া যায়নি"}, 404)
                c.close(); return self.redirect("/cpanel?err=" + quote("সাইট পাওয়া যায়নি"))
            limit = cpanel_storage_limit(c, u); used = cpanel_used(c, u["id"])
            def back(msg="", err="", dir_=""):
                c.close()
                qs = ("?dir=" + quote(dir_)) if dir_ else "?"
                return self.redirect(f"/cpanel/{pid}{qs}" + ("&" if dir_ else "") +
                                     ("msg=" + quote(msg) if msg else "err=" + quote(err)))
            if act == "toggle":
                c.execute("UPDATE cpanel_projects SET enabled=1-enabled WHERE id=?", (pid,))
                c.commit(); c.close(); return self.redirect("/cpanel?msg=" + quote("হয়ে গেছে"))
            if act == "delete":
                c.execute("DELETE FROM cpanel_files WHERE project_id=?", (pid,))
                c.execute("DELETE FROM cpanel_projects WHERE id=?", (pid,))
                shutil.rmtree(php_site_dir(pid), ignore_errors=True)
                c.commit(); c.close(); return self.redirect("/cpanel?msg=" + quote("সাইট delete হয়েছে"))
            if act == "upload":
                if not self.rate_ok("cpanelup", 120):
                    c.close(); return self.send_json({"ok": False, "msg": "একটু পরে আবার চেষ্টা করো"}, 429)
                try:
                    payload = json.loads(raw.decode())
                    data = base64.b64decode(payload.get("data", ""), validate=True)
                except Exception:
                    c.close(); return self.send_json({"ok": False, "msg": "ফাইল পড়া যায়নি"}, 400)
                cur = clean_rel_path(payload.get("dir", ""), allow_empty=True)
                if cur is None: c.close(); return self.send_json({"ok": False, "msg": "ভুল folder"}, 400)
                now = int(time.time()); items = []
                if payload.get("zip") or str(payload.get("path", "")).lower().endswith(".zip"):
                    if len(data) > 12 * 1024 * 1024:
                        c.close(); return self.send_json({"ok": False, "msg": "ZIP 12 MB-এর বেশি হবে না"}, 413)
                    try: zf = zipfile.ZipFile(io.BytesIO(data))
                    except Exception:
                        c.close(); return self.send_json({"ok": False, "msg": "ZIP ফাইল ঠিক নেই"}, 400)
                    infos = [i for i in zf.infolist() if not i.is_dir()]
                    if len(infos) > 500:
                        c.close(); return self.send_json({"ok": False, "msg": "ZIP-এ 500 ফাইলের বেশি হবে না"}, 400)
                    # Ekta root folder-e sob thakle root folder bad diye bosbe (index.html upore asbe)
                    tops = {i.filename.replace("\\", "/").strip("/").split("/")[0] for i in infos}
                    strip_root = len(tops) == 1 and all("/" in i.filename.replace("\\", "/").strip("/") for i in infos)
                    for info in infos:
                        rel = info.filename.replace("\\", "/").strip("/")
                        if strip_root: rel = rel.split("/", 1)[1]
                        rel = clean_rel_path(rel)
                        if not rel or not cpanel_ext_ok(rel): continue
                        if info.file_size > 10 * 1024 * 1024:
                            c.close(); return self.send_json({"ok": False, "msg": f"{rel} 10 MB-এর বেশি"}, 413)
                        items.append(((cur + "/" + rel) if cur else rel, zf.read(info)))
                    if not items:
                        c.close(); return self.send_json({"ok": False, "msg": "ZIP-এ hosting ফাইল পাওয়া যায়নি"}, 400)
                else:
                    rel = clean_rel_path(payload.get("path", ""))
                    if not rel or not cpanel_ext_ok(rel):
                        c.close(); return self.send_json({"ok": False, "msg": "এই ধরনের ফাইল hosting হবে না"}, 400)
                    if len(data) > 10 * 1024 * 1024:
                        c.close(); return self.send_json({"ok": False, "msg": "এক ফাইল 10 MB-এর বেশি হবে না"}, 413)
                    items = [((cur + "/" + rel) if cur else rel, data)]
                # Storage limit: purono file replace hole purono size bad
                delta = 0
                for path_, data_ in items:
                    old = c.execute("SELECT size FROM cpanel_files WHERE project_id=? AND path=? AND is_dir=0",
                                    (pid, path_)).fetchone()
                    delta += len(data_) - (old["size"] if old else 0)
                if limit and used + delta > limit:
                    c.close(); return self.send_json({"ok": False, "msg":
                        f"Storage limit শেষ ({fmt_bytes(used)} / {fmt_bytes(limit)}) — বড় plan কিনো / ফাইল delete করো"}, 413)
                for path_, data_ in items:
                    c.execute("""INSERT INTO cpanel_files(project_id,user_id,path,content,size,is_dir,updated)
                                 VALUES(?,?,?,?,?,0,?) ON CONFLICT(project_id,path) DO UPDATE SET
                                 content=excluded.content,size=excluded.size,is_dir=0,updated=excluded.updated""",
                              (pid, u["id"], path_, data_, len(data_), now))
                m_link, a_link = php_links(c, pid)
                c.commit(); c.close()
                return self.send_json({"ok": True, "files": len(items),
                                       "member_link": m_link, "admin_link": a_link,
                                       "link": (PUBLIC_URL or "") + f"/h/{pid}/"})
            cur = clean_rel_path(f.get("dir", ""), allow_empty=True) or ""
            if act in ("new-file", "new-folder"):
                nm = clean_rel_path(f.get("name", ""))
                if not nm or "/" in nm: return back(err="ঠিক নাম দাও", dir_=cur)
                path_ = (cur + "/" + nm) if cur else nm
                if c.execute("SELECT id FROM cpanel_files WHERE project_id=? AND path=?", (pid, path_)).fetchone():
                    return back(err="এই নামে আগেই আছে", dir_=cur)
                if act == "new-folder":
                    c.execute("INSERT INTO cpanel_files(project_id,user_id,path,content,size,is_dir,updated) VALUES(?,?,?,x'',0,1,?)",
                              (pid, u["id"], path_, int(time.time())))
                    c.commit(); return back(msg="Folder তৈরি হয়েছে", dir_=cur)
                if not cpanel_ext_ok(path_):
                    return back(err="এই ধরনের ফাইল হবে না", dir_=cur)
                data = (b"<!doctype html><html><head><meta charset=utf-8><title>Page</title></head>"
                        b"<body><h1>New Page</h1></body></html>") if path_.lower().endswith((".html", ".htm")) else b""
                if limit and used + len(data) > limit: return back(err="Storage limit শেষ", dir_=cur)
                c.execute("INSERT INTO cpanel_files(project_id,user_id,path,content,size,is_dir,updated) VALUES(?,?,?,?,?,0,?)",
                          (pid, u["id"], path_, data, len(data), int(time.time())))
                c.commit(); return back(msg="ফাইল তৈরি হয়েছে — Edit করে লেখো", dir_=cur)
            if act == "save":
                path_ = clean_rel_path(f.get("path", ""))
                r = c.execute("SELECT * FROM cpanel_files WHERE project_id=? AND path=? AND is_dir=0",
                              (pid, path_ or "")).fetchone() if path_ else None
                if not r: return back(err="ফাইল পাওয়া যায়নি")
                data = f.get("content", "").encode()
                if len(data) > 1024 * 1024: return back(err="Edit ফাইল 1 MB-এর বেশি হবে না")
                if limit and used - r["size"] + len(data) > limit: return back(err="Storage limit শেষ")
                c.execute("UPDATE cpanel_files SET content=?,size=?,updated=? WHERE id=?",
                          (data, len(data), int(time.time()), r["id"]))
                c.commit()
                parent = path_.rsplit("/", 1)[0] if "/" in path_ else ""
                return back(msg="Save হয়েছে", dir_=parent)
            if act == "delete-file":
                path_ = clean_rel_path(f.get("path", ""))
                if not path_: return back(err="ভুল ফাইল", dir_=cur)
                c.execute("DELETE FROM cpanel_files WHERE project_id=? AND (path=? OR path LIKE ?)",
                          (pid, path_, path_ + "/%"))
                c.commit(); return back(msg="Delete হয়েছে", dir_=cur)
            if act == "rename":
                path_ = clean_rel_path(f.get("path", ""))
                nm = clean_rel_path(f.get("new_name", ""))
                if not path_ or not nm or "/" in nm: return back(err="ঠিক নাম দাও", dir_=cur)
                parent = path_.rsplit("/", 1)[0] if "/" in path_ else ""
                dest = (parent + "/" + nm) if parent else nm
                if dest == path_: return back(msg="একই নাম আছে", dir_=cur)
                if c.execute("SELECT id FROM cpanel_files WHERE project_id=? AND (path=? OR path LIKE ?)",
                             (pid, dest, dest + "/%")).fetchone():
                    return back(err="এই নামে আগেই আছে", dir_=cur)
                rows = c.execute("SELECT id,path,is_dir FROM cpanel_files WHERE project_id=? AND (path=? OR path LIKE ?)",
                                 (pid, path_, path_ + "/%")).fetchall()
                if not rows: return back(err="ফাইল পাওয়া যায়নি", dir_=cur)
                for r in rows:
                    if not r["is_dir"] and not cpanel_ext_ok(dest + r["path"][len(path_):]):
                        return back(err="এই ধরনের ফাইল হবে না", dir_=cur)
                for r in rows:
                    c.execute("UPDATE cpanel_files SET path=? WHERE id=?",
                              (dest + r["path"][len(path_):], r["id"]))
                c.commit(); return back(msg="Rename হয়েছে", dir_=cur)
        # member site toggle/delete (POST-only, CSRF checked)
        m = re.match(r"^/(toggle|delete)/(.+)$", p)
        if m:
            act, sid = m.groups()
            if act == "toggle": c.execute("UPDATE sites SET enabled=1-enabled WHERE id=? AND user_id=?", (sid, u["id"]))
            else: c.execute("DELETE FROM sites WHERE id=? AND user_id=?", (sid, u["id"]))
            c.commit(); c.close(); return self.redirect("/sites?msg=" + quote("হয়ে গেছে"))
        if p == "/create" or p.startswith("/edit/"):
            if not self.rate_ok("create", 30): return self.redirect("/create?err=" + quote("একটু পরে আবার চেষ্টা করো"))
            if maint: return self.redirect("/create?err=" + quote("Maintenance চলছে, পরে চেষ্টা করো"))
            html_code = f.get("html", ""); name = re.sub(r"[<>]", "", f.get("name", "Page"))[:80] or "Page"
            maxkb = int(float(setting(c, "max_html_kb") or 512))
            if len(html_code.encode()) > maxkb * 1024:
                return self.redirect("/create?err=" + quote(f"HTML {maxkb}KB-এর বেশি হবে না"))
            if p.startswith("/edit/"):
                c.execute("UPDATE sites SET name=?,html=? WHERE id=? AND user_id=?", (name, html_code, p[6:], u["id"]))
                c.commit(); c.close(); return self.redirect("/sites?msg=" + quote("Save হয়েছে"))
            if not is_admin(u) and setting(c, "site_hosting_on") != "1":
                c.close(); return self.redirect("/?err=" + quote("Site Hosting এখন Admin বন্ধ রেখেছে"))
            if not is_admin(u):
                pi = plan_info(c, u)
                if not pi["active"]:
                    c.close(); return self.redirect("/plan?err=" + quote("Hosting করতে আগে Plan কিনো"))
                if pi["sites"] and total_site_count(c, u["id"]) >= pi["sites"]:
                    c.close(); return self.redirect("/plan?err=" + quote(f"তোমার plan-এ {pi['sites']}টা সাইটের limit শেষ, বড় plan কিনো"))
            sid = gen_site_id(c)
            c.execute("INSERT INTO sites(id,user_id,name,html,created) VALUES(?,?,?,?,?)", (sid, u["id"], name, html_code, int(time.time())))
            notify_site_hosting(c, u, "এক পেজের HTML লিংক", name,
                                (PUBLIC_URL or "") + f"/s/{sid}", 1, len(html_code.encode()))
            c.commit(); c.close()
            return self.redirect("/sites?msg=" + quote(f"লিংক তৈরি: /s/{sid}"))
        if p == "/gift/redeem":
            if maint: return self.redirect("/gift?err=" + quote("Maintenance চলছে"))
            if setting(c, "gift_on") != "1":
                c.close(); return self.redirect("/gift?err=" + quote("Gift Code এখন Admin বন্ধ রেখেছে"))
            if not self.rate_ok("gift", 20):
                c.close(); return self.redirect("/gift?err=" + quote("একটু পরে আবার চেষ্টা করো"))
            code = re.sub(r"\s+", "", str(f.get("code", ""))).upper()
            g = c.execute("SELECT * FROM gift_codes WHERE upper(code)=?", (code,)).fetchone()
            if not g or not g["enabled"]:
                c.close(); return self.redirect("/gift?err=" + quote("Gift Code ঠিক নেই / বন্ধ আছে"))
            if g["expires"] and g["expires"] < int(time.time()):
                c.close(); return self.redirect("/gift?err=" + quote("Gift Code-এর মেয়াদ শেষ"))
            if c.execute("SELECT id FROM gift_redemptions WHERE gift_id=? AND user_id=?",
                         (g["id"], u["id"])).fetchone():
                c.close(); return self.redirect("/gift?err=" + quote("এই Gift Code তুমি আগেই redeem করেছো"))
            # max_use claim: ekbare ekjon-i slot pabe, double redeem hobe na
            claim = c.execute("""UPDATE gift_codes SET used=used+1 WHERE id=? AND enabled=1
                                 AND (max_use=0 OR used<max_use)""", (g["id"],))
            if not claim.rowcount:
                c.rollback(); c.close()
                return self.redirect("/gift?err=" + quote("Gift Code-এর limit শেষ হয়ে গেছে"))
            pl = c.execute("SELECT * FROM plans WHERE id=?", (g["plan_id"],)).fetchone() if g["plan_id"] else None
            amount = float(g["amount"] or 0)
            try:
                c.execute("""INSERT INTO gift_redemptions(gift_id,user_id,amount,plan_name,created)
                             VALUES(?,?,?,?,?)""",
                          (g["id"], u["id"], amount, pl["name"] if pl else "", int(time.time())))
            except Exception:
                c.rollback(); c.close()
                return self.redirect("/gift?err=" + quote("এই Gift Code তুমি আগেই redeem করেছো"))
            if amount:
                c.execute("UPDATE users SET balance=balance+? WHERE id=?", (amount, u["id"]))
            if pl:
                apply_plan(c, u, pl)
                c.execute("""INSERT INTO plan_sales(user_id,plan_id,plan_name,price,days,site_limit,
                             cpanel,storage_mb,bot,bot_limit,created) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                          (u["id"], pl["id"], pl["name"] + " (Gift)", 0, pl["days"], pl["site_limit"],
                           int(pl["cpanel"] or 0), int(pl["storage_mb"] or 0),
                           int(pl["bot"] or 0), int(pl["bot_limit"] or 0), int(time.time())))
            c.commit(); c.close()
            tg_notify(ADMIN_TG_ID, f"<b>Gift Code Redeem</b>\nMember: {esc(u['name'] or 'Member')} "
                      f"(ID: {esc(u['telegram_id'] or u['id'])})\nCode: <code>{esc(g['code'])}</code>"
                      + (f"\nBalance: {money(amount)}" if amount else "")
                      + (f"\nPlan: {esc(pl['name'])}" if pl else ""))
            got = []
            if amount: got.append(money(amount) + " ব্যালেন্স")
            if pl: got.append(pl["name"] + " plan")
            return self.redirect("/gift?msg=" + quote("Gift Code সফল! পেয়েছো: " + (" + ".join(got) or "—")))
        if p.startswith("/plan/buy/"):
            if maint: return self.redirect("/plan?err=" + quote("Maintenance চলছে"))
            pl = c.execute("SELECT * FROM plans WHERE id=? AND enabled=1", (p.rsplit("/", 1)[1],)).fetchone()
            if not pl: c.close(); return self.redirect("/plan?err=" + quote("Plan পাওয়া যায়নি"))
            adm_buy = is_admin(u)
            price = 0.0 if adm_buy else float(pl["price"] or 0)  # Admin ID theke taka kate na
            if not adm_buy:
                cur = c.execute("UPDATE users SET balance=balance-? WHERE id=? AND balance>=?", (price, u["id"], price))
                if not cur.rowcount:
                    c.close(); return self.redirect("/deposit?err=" + quote(f"ব্যালেন্স কম, {pl['name']} plan-এর দাম {money(price)} — আগে ডিপোজিট করো"))
            now = int(time.time())
            apply_plan(c, u, pl)
            c.execute("""INSERT INTO plan_sales(user_id,plan_id,plan_name,price,days,site_limit,cpanel,storage_mb,bot,bot_limit,created)
                         VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                      (u["id"], pl["id"], pl["name"], price, pl["days"], pl["site_limit"],
                       int(pl["cpanel"] or 0), int(pl["storage_mb"] or 0),
                       int(pl["bot"] or 0), int(pl["bot_limit"] or 0), now))
            ref_tg, ref_amt = (None, 0) if adm_buy else refer_reward(c, u, price)
            c.commit(); c.close()
            if ref_tg and ref_amt:
                tg_notify(ref_tg, f"<b>Refer আয় হয়েছে!</b>\nতোমার refer করা member plan কিনেছে।\n{money(ref_amt)} তোমার ব্যালেন্সে যোগ হয়েছে।")
            extra = (" — cPanel খুলেছে!" if pl["cpanel"] else "") + (" Bot Hosting খুলেছে!" if pl["bot"] else "")
            return self.redirect("/plan?msg=" + quote(f"{pl['name']} plan চালু হয়েছে" + (extra or ", এখন hosting করতে পারবে")))
        if p in ("/deposit/manual", "/deposit/auto"):
            if not self.rate_ok("deposit", 15): return self.redirect("/deposit?err=" + quote("একটু পরে আবার চেষ্টা করো"))
            if maint: return self.redirect("/deposit?err=" + quote("Maintenance চলছে"))
            try: amount = float(str(f.get("amount", "0")).replace(",", ""))
            except Exception: amount = 0
            if not math.isfinite(amount): amount = 0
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
                cur = c.execute("INSERT INTO deposits(user_id,kind,method,amount,trx_id,created) VALUES(?,?,?,?,?,?)",
                          (u["id"], "manual", method, amount, trx, int(time.time())))
                dep_id = cur.lastrowid; c.commit(); c.close()
                kb = [[btn("✅ Approve", "success", "check", callback_data=f"dep_approve_{dep_id}"),
                       btn("❌ Reject", "danger", callback_data=f"dep_reject_{dep_id}")]]
                if PUBLIC_URL.startswith("https://"):
                    kb.append([btn("🛡️ Admin Panel খোলো", "primary", web_app={"url": PUBLIC_URL + "/admin?tab=deposits"})])
                tg_notify(ADMIN_TG_ID,
                    f"<b>নতুন Manual Deposit</b>\nMember: {esc(u['name'] or 'Member')} (ID: {esc(u['telegram_id'] or u['id'])})\n"
                    f"Amount: <b>{money(amount)}</b> · {esc(method.title())}\nTrxID: <code>{esc(trx)}</code>\nDeposit #{dep_id}",
                    kb)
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
                tgt = c.execute("SELECT telegram_id,balance FROM users WHERE id=?", (uid,)).fetchone()
                if tgt and str(tgt["telegram_id"] or "") == str(ADMIN_TG_ID) and \
                   (f.get("act") == "cut" or (f.get("act") == "set" and amt < float(tgt["balance"] or 0))):
                    c.close(); return self.redirect("/admin?tab=users&err=" + quote("Admin ID থেকে টাকা কাটা যাবে না"))
                if f.get("act") == "add": c.execute("UPDATE users SET balance=balance+? WHERE id=?", (amt, uid))
                elif f.get("act") == "cut": c.execute("UPDATE users SET balance=MAX(0,balance-?) WHERE id=?", (amt, uid))
                else: c.execute("UPDATE users SET balance=? WHERE id=?", (max(0, amt), uid))
                c.commit(); c.close(); return self.redirect("/admin?tab=users&msg=" + quote("Balance update হয়েছে"))
            if p == "/admin/quick":
                for k in ("auto_on", "manual_on", "maintenance", "refer_on", "force_join_on", "bot_hosting_on", "notify_site_on", "notify_bot_on", "site_hosting_on", "cpanel_on", "gift_on"):
                    set_setting(c, k, "1" if f.get(k) else "0")
                c.commit(); c.close(); return self.redirect("/admin?msg=" + quote("Save হয়েছে"))
            if p == "/admin/settings":
                for k in ("site_name", "welcome", "bot_welcome", "cpanel_welcome",
                          "announcement", "max_html_kb"):
                    set_setting(c, k, f.get(k, ""))
                for k in ("maintenance", "site_hosting_on", "cpanel_on", "bot_hosting_on",
                          "gift_on", "auto_on", "manual_on", "refer_on", "force_join_on",
                          "home_btn_bot", "home_btn_site", "home_btn_cpanel", "home_btn_plan",
                          "home_btn_deposit", "home_btn_gift", "home_btn_refer", "home_btn_sites"):
                    set_setting(c, k, "1" if f.get(k) else "0")
                c.commit(); _join_cache.clear(); c.close()
                return self.redirect("/admin?tab=settings&msg=" + quote("Save হয়েছে — Welcome/Home button/ON-OFF সব set"))
            if p == "/admin/hosting-settings":
                if f.get("which") == "cpanel":
                    set_setting(c, "cpanel_on", "1" if f.get("cpanel_on") else "0"); tab_h = "cpanel"
                else:
                    set_setting(c, "site_hosting_on", "1" if f.get("site_hosting_on") else "0"); tab_h = "sites"
                c.commit(); c.close()
                return self.redirect(f"/admin?tab={tab_h}&msg=" + quote("Save হয়েছে"))
            if p == "/admin/gift-settings":
                set_setting(c, "gift_on", "1" if f.get("gift_on") else "0")
                c.commit(); c.close(); return self.redirect("/admin?tab=gift&msg=" + quote("Save হয়েছে"))
            if p == "/admin/gift-create":
                try:
                    amount = max(0.0, float(f.get("amount") or 0))
                    max_use = max(0, int(float(f.get("max_use") or 0)))
                    days = max(0, int(float(f.get("days") or 0)))
                except Exception:
                    c.close(); return self.redirect("/admin?tab=gift&err=" + quote("Amount/limit/din সংখ্যায় দাও"))
                plan_id = f.get("plan_id") or None
                pl = c.execute("SELECT * FROM plans WHERE id=?", (plan_id,)).fetchone() if plan_id else None
                if plan_id and not pl:
                    c.close(); return self.redirect("/admin?tab=gift&err=" + quote("Plan পাওয়া যায়নি"))
                if not amount and not pl:
                    c.close(); return self.redirect("/admin?tab=gift&err=" + quote("ব্যালেন্স বা Plan যেকোনো একটা দাও"))
                code = re.sub(r"[^A-Z0-9-]", "", str(f.get("code", "")).upper().strip())
                if code:
                    if not (4 <= len(code) <= 40):
                        c.close(); return self.redirect("/admin?tab=gift&err=" + quote("Code 4-40 অক্ষর, শুধু letter/number/- দাও"))
                    if c.execute("SELECT id FROM gift_codes WHERE upper(code)=?", (code,)).fetchone():
                        c.close(); return self.redirect("/admin?tab=gift&err=" + quote("এই Code আগেই আছে, অন্য Code দাও"))
                else:
                    code = gen_gift_code(c)
                expires = int(time.time()) + days * 86400 if days else 0
                c.execute("""INSERT INTO gift_codes(code,amount,plan_id,max_use,expires,note,created)
                             VALUES(?,?,?,?,?,?,?)""",
                          (code, amount, pl["id"] if pl else None, max_use, expires,
                           re.sub(r"[<>]", "", str(f.get("note", "")))[:80], int(time.time())))
                c.commit(); c.close()
                return self.redirect("/admin?tab=gift&msg=" + quote(f"Gift Code তৈরি হয়েছে: {code}"))
            if p in ("/admin/all-sites-off", "/admin/all-sites-on",
                     "/admin/all-cpanel-off", "/admin/all-cpanel-on", "/admin/all-bots-stop"):
                if p == "/admin/all-bots-stop":
                    ids = [r["id"] for r in c.execute("SELECT id FROM bot_projects").fetchall()]
                    c.close()
                    for pid_a in ids: bot_stop(pid_a)
                    return self.redirect("/admin?tab=bots&msg=" + quote("সব Bot OFF (Stop) করা হয়েছে"))
                val = 1 if p.endswith("-on") else 0
                if "sites" in p:
                    c.execute("UPDATE sites SET enabled=?", (val,)); tab_a = "sites"
                else:
                    c.execute("UPDATE cpanel_projects SET enabled=?", (val,)); tab_a = "cpanel"
                c.commit(); c.close()
                return self.redirect(f"/admin?tab={tab_a}&msg=" + quote("সব " + ("ON" if val else "OFF") + " করা হয়েছে"))
            if p == "/admin/plan-save":
                name = re.sub(r"[<>]", "", f.get("name", "Plan"))[:60] or "Plan"
                try:
                    price = max(0.0, float(f.get("price", 0) or 0))
                    days = max(0, int(float(f.get("days", 0) or 0)))
                    slimit = max(0, int(float(f.get("site_limit", 0) or 0)))
                    storage = max(0, int(float(f.get("storage_mb", 0) or 0)))
                    botlimit = max(0, int(float(f.get("bot_limit", 0) or 0)))
                except Exception:
                    c.close(); return self.redirect("/admin?tab=plans&err=" + quote("Price/Days/Site limit সংখ্যায় দাও"))
                enabled = 1 if f.get("enabled") else 0
                cp_on = 1 if f.get("cpanel") else 0
                bot_on = 1 if f.get("bot") else 0
                if f.get("plan_id"):
                    c.execute("""UPDATE plans SET name=?,price=?,days=?,site_limit=?,enabled=?,
                                 cpanel=?,storage_mb=?,bot=?,bot_limit=? WHERE id=?""",
                              (name, price, days, slimit, enabled, cp_on, storage, bot_on, botlimit, f["plan_id"]))
                else:
                    c.execute("""INSERT INTO plans(name,price,days,site_limit,enabled,cpanel,storage_mb,bot,bot_limit,created)
                                 VALUES(?,?,?,?,?,?,?,?,?,?)""",
                              (name, price, days, slimit, enabled, cp_on, storage, bot_on, botlimit, int(time.time())))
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
                c.execute("""UPDATE users SET plan_id=?,plan_name=?,plan_until=?,plan_sites=?,
                             plan_cpanel=?,plan_storage_mb=?,plan_bot=?,plan_bot_limit=? WHERE id=?""",
                          (pl["id"], pl["name"], until, pl["site_limit"],
                           int(pl["cpanel"] or 0), int(pl["storage_mb"] or 0),
                           int(pl["bot"] or 0), int(pl["bot_limit"] or 0), usr["id"]))
                c.commit(); c.close()
                return self.redirect("/admin?tab=users&msg=" + quote(f"{pl['name']} plan দেওয়া হয়েছে"))
            if p == "/admin/notify-settings":
                for k in ("notify_site_on", "notify_bot_on", "notify_bot_code_on", "notify_self_on"):
                    set_setting(c, k, "1" if f.get(k) else "0")
                cid = str(f.get("notify_chat_id", "") or "").strip()
                if cid and not re.fullmatch(r"-?\d+", cid):
                    c.close(); return self.redirect("/admin?tab=notify&err=" + quote("Chat ID শুধু সংখ্যায় দাও, বা খালি রাখো (তোমার কাছেই যাবে)"))
                set_setting(c, "notify_chat_id", cid)
                c.commit(); c.close(); return self.redirect("/admin?tab=notify&msg=" + quote("Save হয়েছে"))
            if p == "/admin/notify-test":
                chat = _notify_chat(c); c.close()
                if not BOT_TOKEN:
                    return self.redirect("/admin?tab=notify&err=" + quote("Bot token সেট নেই — Railway env BOT_TOKEN দাও"))
                tg_notify(chat, "<b>🔔 Hosting Notice Test</b>\nSetting ঠিক আছে। এখন থেকে কেউ site hosting করলে "
                                "ID + লিংক, bot hosting করলে ID + bot username + coding ZIP এই বটেই আসবে।")
                return self.redirect("/admin?tab=notify&msg=" + quote("Test message পাঠানো হয়েছে — বটে দেখো"))
            if p == "/admin/refer-settings":
                set_setting(c, "refer_on", "1" if f.get("refer_on") else "0")
                try:
                    set_setting(c, "refer_bonus", str(max(0.0, float(f.get("refer_bonus") or 0))))
                    set_setting(c, "refer_percent", str(max(0.0, min(100.0, float(f.get("refer_percent") or 0)))))
                except Exception:
                    c.close(); return self.redirect("/admin?tab=refer&err=" + quote("Bonus/percent সংখ্যায় দাও"))
                c.commit(); c.close(); return self.redirect("/admin?tab=refer&msg=" + quote("Save হয়েছে"))
            if p == "/admin/force-join-settings":
                set_setting(c, "force_join_on", "1" if f.get("force_join_on") else "0")
                c.commit(); _join_cache.clear(); c.close()
                return self.redirect("/admin?tab=force-join&msg=" + quote("Save হয়েছে"))
            if p == "/admin/channel-add":
                name = re.sub(r"[<>]", "", f.get("name", "Channel"))[:80] or "Channel"
                link = f.get("link", "").strip(); chat_id = f.get("chat_id", "").strip()
                uname = ""
                m2 = re.search(r"(?:t\.me/|@)([A-Za-z0-9_]{4,})", link)
                if m2: uname = m2.group(1)
                if not chat_id and uname: chat_id = "@" + uname
                if not link.startswith("http") and uname: link = "https://t.me/" + uname
                if not chat_id or not link.startswith("https://t.me/"):
                    c.close(); return self.redirect("/admin?tab=force-join&err=" + quote("ঠিক channel link দাও, যেমন https://t.me/yourchannel"))
                c.execute("INSERT INTO channels(name,link,chat_id,created) VALUES(?,?,?,?)",
                          (name, link, chat_id, int(time.time())))
                c.commit(); _join_cache.clear(); c.close()
                return self.redirect("/admin?tab=force-join&msg=" + quote("Channel যোগ হয়েছে — এখন Test করো, বট channel-এর Admin আছে কিনা"))
            m = re.match(r"^/admin/channel-(toggle|delete|test)/(.+)$", p)
            if m:
                act, ident = m.groups()
                if act == "toggle": c.execute("UPDATE channels SET enabled=1-enabled WHERE id=?", (ident,))
                elif act == "delete": c.execute("DELETE FROM channels WHERE id=?", (ident,))
                else:
                    ch = c.execute("SELECT * FROM channels WHERE id=?", (ident,)).fetchone(); c.close()
                    if not ch: return self.redirect("/admin?tab=force-join&err=" + quote("Channel পাওয়া যায়নি"))
                    r = tg_api("getChatMember", {"chat_id": ch["chat_id"], "user_id": int(ADMIN_TG_ID)})
                    if r.get("ok"):
                        st = (r.get("result") or {}).get("status", "")
                        return self.redirect("/admin?tab=force-join&msg=" + quote(
                            f"Test ঠিক আছে — বট channel check করতে পারছে, তোমার status: {st}"))
                    desc = str(r.get("description", ""))[:160]
                    return self.redirect("/admin?tab=force-join&err=" + quote(
                        f"Test fail: {desc} — বটকে channel-এর Admin করো, link/Chat ID ঠিক আছে কিনা দেখো"))
                c.commit(); _join_cache.clear(); c.close()
                return self.redirect("/admin?tab=force-join&msg=" + quote("হয়ে গেছে"))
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
            if p == "/admin/bot-settings":
                set_setting(c, "bot_hosting_on", "1" if f.get("bot_hosting_on") else "0")
                c.commit(); c.close()
                return self.redirect("/admin?tab=bots&msg=" + quote("Save হয়েছে — বন্ধ থাকলে member bot auto বন্ধ হবে"))
            m = re.match(r"^/admin/(ban|del-user|toggle-site|del-site|dep-approve|dep-reject|plan-delete|toggle-cpanel|del-cpanel|bot-toggle|bot-delete|bot-restart|gift-toggle|gift-delete)/(.+)$", p)
            if m:
                act, ident = m.groups()
                if act == "bot-toggle":
                    pr_b = c.execute("SELECT * FROM bot_projects WHERE id=?", (ident,)).fetchone()
                    c.close()
                    if pr_b and bot_live_status(pr_b) == "running": bot_stop(ident)
                    elif pr_b: bot_start(ident, manual=True)
                    return self.redirect("/admin?tab=bots&msg=" + quote("হয়ে গেছে"))
                elif act == "bot-delete":
                    c.close(); bot_delete(ident)
                    return self.redirect("/admin?tab=bots&msg=" + quote("Bot delete হয়েছে"))
                elif act == "bot-restart":
                    c.close(); bot_stop(ident, keep_desired=True)
                    ok_r, msg_r = bot_start(ident, manual=True)
                    return self.redirect("/admin?tab=bots&" + ("msg=" if ok_r else "err=") + quote(msg_r))
                elif act == "gift-toggle":
                    c.execute("UPDATE gift_codes SET enabled=1-enabled WHERE id=?", (ident,))
                    c.commit(); c.close(); return self.redirect("/admin?tab=gift&msg=" + quote("হয়ে গেছে"))
                elif act == "gift-delete":
                    c.execute("DELETE FROM gift_codes WHERE id=?", (ident,))
                    c.commit(); c.close(); return self.redirect("/admin?tab=gift&msg=" + quote("Gift Code delete হয়েছে"))
                elif act == "ban":
                    c.execute("UPDATE users SET banned=1-banned WHERE id=? AND (telegram_id IS NULL OR telegram_id!=?)", (ident, str(ADMIN_TG_ID)))
                    c.commit()
                    usr_b = c.execute("SELECT banned FROM users WHERE id=?", (ident,)).fetchone()
                    if usr_b and usr_b["banned"]:
                        for bp in c.execute("SELECT id FROM bot_projects WHERE user_id=?", (ident,)).fetchall():
                            bot_stop(bp["id"], keep_desired=True, reason="আইডি ব্যান")
                    c.close(); return self.redirect("/admin?tab=users&msg=" + quote("হয়ে গেছে"))
                elif act == "del-user":
                    for bp in c.execute("SELECT id FROM bot_projects WHERE user_id=?", (ident,)).fetchall():
                        bot_delete(bp["id"])
                    c = db()
                    c.execute("DELETE FROM cpanel_files WHERE user_id=?", (ident,))
                    c.execute("DELETE FROM cpanel_projects WHERE user_id=?", (ident,))
                    c.execute("DELETE FROM sites WHERE user_id=?", (ident,))
                    c.execute("DELETE FROM deposits WHERE user_id=?", (ident,))
                    c.execute("DELETE FROM sessions WHERE user_id=?", (ident,))
                    c.execute("DELETE FROM users WHERE id=? AND (telegram_id IS NULL OR telegram_id!=?)", (ident, str(ADMIN_TG_ID)))
                elif act == "toggle-site": c.execute("UPDATE sites SET enabled=1-enabled WHERE id=?", (ident,))
                elif act == "del-site": c.execute("DELETE FROM sites WHERE id=?", (ident,))
                elif act == "plan-delete": c.execute("DELETE FROM plans WHERE id=?", (ident,))
                elif act == "toggle-cpanel": c.execute("UPDATE cpanel_projects SET enabled=1-enabled WHERE id=?", (ident,))
                elif act == "del-cpanel":
                    c.execute("DELETE FROM cpanel_files WHERE project_id=?", (ident,))
                    c.execute("DELETE FROM cpanel_projects WHERE id=?", (ident,))
                elif act in ("dep-approve", "dep-reject"):
                    d = c.execute("SELECT * FROM deposits WHERE id=?", (ident,)).fetchone()
                    done = False
                    if d and act == "dep-approve": done = credit_once(c, int(ident), "approved")
                    elif d:
                        done = bool(c.execute("UPDATE deposits SET status='rejected' WHERE id=? AND credited=0 AND status='pending'",
                                              (ident,)).rowcount)
                    if d and done:
                        usr = c.execute("SELECT telegram_id FROM users WHERE id=?", (d["user_id"],)).fetchone()
                        if usr:
                            tg_notify(usr["telegram_id"],
                                f"<b>Manual Deposit {'সফল' if act=='dep-approve' else 'Reject হয়েছে'}</b>\n"
                                + (f"{money(d['amount'])} ব্যালেন্সে যোগ হয়েছে।" if act == "dep-approve"
                                   else "টাকা পাঠিয়ে থাকলে সঠিক TrxID দিয়ে আবার দাও / সাপোর্টে বলো।"))
                c.commit(); c.close()
                tab = {"ban": "users", "del-user": "users", "toggle-site": "sites", "del-site": "sites", "plan-delete": "plans", "toggle-cpanel": "cpanel", "del-cpanel": "cpanel", "bot-toggle": "bots", "bot-delete": "bots"}.get(act, "deposits")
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
    me = tg_api("getMe", {})
    if me.get("ok") and (me.get("result") or {}).get("username"):
        c = db(); set_setting(c, "bot_username", me["result"]["username"]); c.commit(); c.close()
    if PUBLIC_URL.startswith("https://"):
        tg_api("setChatMenuButton", {"menu_button": {"type": "web_app", "text": "🚀 Open App",
                                                     "web_app": {"url": PUBLIC_URL + "/"}}})
        tg_api("setMyCommands", {"commands": [
            {"command": "start", "description": "🚀 শুরু করো"}, {"command": "app", "description": "🏠 Member Panel"},
            {"command": "create", "description": "🌐 All Coding Hosting"}, {"command": "sites", "description": "🌐 আমার সাইট"},
            {"command": "plan", "description": "👑 Plan কিনো"}, {"command": "cpanel", "description": "🖥️ cPanel বড় সাইট"},
            {"command": "bothosting", "description": "🤖 Bot Hosting (Python Bot)"},
            {"command": "refer", "description": "🎁 Refer করে আয়"},
            {"command": "gift", "description": "🎁 Gift Code"},
            {"command": "deposit", "description": "💰 ডিপোজিট"}, {"command": "balance", "description": "💳 ব্যালেন্স"},
            {"command": "admin", "description": "🛡️ Admin Panel"}]})
    offset = 0
    pages = {"/start": ("/", "🏠 Member Panel খোলো"), "/app": ("/", "🏠 Member Panel খোলো"),
             "/create": ("/create", "🌐 All Coding Hosting"), "/sites": ("/sites", "🌐 আমার সাইট"),
             "/plan": ("/plan", "👑 Plan কিনো"), "/cpanel": ("/cpanel", "🖥️ cPanel খোলো"),
             "/bothosting": ("/bot", "🤖 Bot Hosting খোলো"), "/bot": ("/bot", "🤖 Bot Hosting খোলো"),
             "/refer": ("/refer", "🎁 Refer Link দেখো"), "/gift": ("/gift", "🎁 Gift Code Redeem"),
             "/deposit": ("/deposit", "💰 ডিপোজিট করো"), "/balance": ("/profile", "💳 ব্যালেন্স দেখো"),
             "/admin": ("/admin", "🛡️ Admin Panel খোলো")}
    while True:
        try:
            r = tg_api("getUpdates", {"offset": offset, "timeout": 25})
            for upd in r.get("result", []):
                offset = upd["update_id"] + 1
                cb = upd.get("callback_query") or {}
                if cb:
                    frm = str((cb.get("from") or {}).get("id", ""))
                    data = cb.get("data", "")
                    chat_id = ((cb.get("message") or {}).get("chat") or {}).get("id")
                    if frm != str(ADMIN_TG_ID):
                        tg_api("answerCallbackQuery", {"callback_query_id": cb["id"],
                                                       "text": "শুধু Admin পারবে", "show_alert": True}); continue
                    mdep = re.match(r"^dep_(approve|reject)_(\d+)$", data)
                    if mdep:
                        act, dep_id = mdep.groups(); c = db()
                        d = c.execute("SELECT * FROM deposits WHERE id=?", (int(dep_id),)).fetchone()
                        done, note = False, "Deposit পাওয়া যায়নি / আগেই শেষ"
                        if d and act == "approve":
                            done = credit_once(c, int(dep_id), "approved")
                            note = f"Approve হয়েছে, {money(d['amount'])} credit হয়েছে" if done else "আগেই credit হয়েছে"
                        elif d:
                            done = bool(c.execute("UPDATE deposits SET status='rejected' WHERE id=? AND credited=0 AND status='pending'",
                                                  (int(dep_id),)).rowcount)
                            note = "Reject হয়েছে" if done else "আগেই শেষ হয়ে গেছে"
                        usr = c.execute("SELECT telegram_id FROM users WHERE id=?", (d["user_id"],)).fetchone() if d else None
                        c.commit(); c.close()
                        tg_api("answerCallbackQuery", {"callback_query_id": cb["id"], "text": note, "show_alert": True})
                        if chat_id and d:
                            tg_api("sendMessage", {"chat_id": chat_id, "parse_mode": "HTML",
                                "text": f"<b>Manual Deposit #{dep_id}</b> — {note}"})
                        if usr and done:
                            tg_notify(usr["telegram_id"],
                                f"<b>Manual Deposit {'সফল' if act=='approve' else 'Reject হয়েছে'}</b>\n"
                                + (f"{money(d['amount'])} ব্যালেন্সে যোগ হয়েছে।" if act == "approve"
                                   else "টাকা পাঠিয়ে থাকলে সঠিক TrxID দিয়ে আবার দাও / সাপোর্টে বলো।"))
                    continue
                m = upd.get("message") or {}
                chat = (m.get("chat") or {}).get("id"); text = (m.get("text") or "").strip()
                if not chat or not text.startswith("/"): continue
                cmd = text.split()[0].split("@")[0].lower()
                if cmd not in pages: cmd = "/start"
                # user record + refer attribution (notun user hole)
                frm = m.get("from") or {}
                ref_code = ""
                parts = text.split()
                if cmd == "/start" and len(parts) > 1 and parts[1].startswith("ref_"):
                    ref_code = parts[1][4:]
                c = db()
                usr, _new = ensure_tg_user(c, frm.get("id"),
                    ((frm.get("first_name", "") + " " + frm.get("last_name", "")).strip()), ref_code,
                    username=str(frm.get("username", "") or ""))
                missing = force_join_missing(c, usr, fresh=True) if cmd in ("/start", "/app") else []
                welcome_txt = setting(c, "welcome"); site_nm = setting(c, "site_name")
                bal_txt = money(usr["balance"]); pi_bot = plan_info(c, usr)
                plan_txt = ("Admin — সব খোলা" if is_admin(usr) else
                            (f"{pi_bot['name']} plan · {'Lifetime' if pi_bot['lifetime'] else str(pi_bot['days_left']) + ' দিন বাকি'}"
                             if pi_bot["active"] else "Plan নেই — Plan কিনে hosting করো"))
                c.close()
                if missing and PUBLIC_URL.startswith("https://"):
                    kb = [[btn(f"📢 Join: {ch['name']}", "primary", url=ch["link"])] for ch in missing]
                    kb.append([btn("✅ Join করেছি — Panel খোলো", "success", "check", web_app={"url": PUBLIC_URL + "/?recheck=1"})])
                    tg_send({"chat_id": chat, "parse_mode": "HTML",
                        "text": "📢 <b>আগে Channel Join করো</b>\nনিচের channel গুলোতে join না করলে panel ব্যবহার করা যাবে না। Join করে Panel খোলো।",
                        "reply_markup": {"inline_keyboard": kb}}); continue
                path, label = pages[cmd]
                if cmd == "/admin" and str((m.get("from") or {}).get("id")) != str(ADMIN_TG_ID):
                    tg_api("sendMessage", {"chat_id": chat, "text": "Admin Panel শুধু Admin-এর জন্য।"}); continue
                if not PUBLIC_URL.startswith("https://"):
                    tg_api("sendMessage", {"chat_id": chat, "text": "Server-এ PUBLIC_URL সেট করা নেই, Admin-কে বলো।"}); continue
                kb = [[btn(label, "success", "check", web_app={"url": PUBLIC_URL + path})]]
                if cmd in ("/start", "/app"):
                    kb = [[btn("🏠 Member Panel", "primary", web_app={"url": PUBLIC_URL + "/"}),
                           btn("🌐 All Coding Hosting", "success", web_app={"url": PUBLIC_URL + "/create"})],
                          [btn("🌐 আমার সাইট", "success", web_app={"url": PUBLIC_URL + "/sites"}),
                           btn("👑 Plan কিনো", "danger", "diamond", web_app={"url": PUBLIC_URL + "/plan"})],
                          [btn("⚡ Auto Pay", "success", web_app={"url": PUBLIC_URL + "/deposit/auto-pay"}),
                           btn("💳 Manually Pay", "primary", web_app={"url": PUBLIC_URL + "/deposit/manual-pay"})],
                          [btn("🎁 Refer আয়", "danger", web_app={"url": PUBLIC_URL + "/refer"}),
                           btn("🎁 Gift Code", "danger", web_app={"url": PUBLIC_URL + "/gift"})],
                          [btn("👤 প্রোফাইল", "primary", web_app={"url": PUBLIC_URL + "/profile"})],
                          [btn("🖥️ cPanel — বড় সাইট", "primary", web_app={"url": PUBLIC_URL + "/cpanel"}),
                           btn("🤖 Bot Hosting", "danger", web_app={"url": PUBLIC_URL + "/bot"})]]
                    if str((m.get("from") or {}).get("id")) == str(ADMIN_TG_ID):
                        kb.append([btn("🛡️ Admin Panel", "danger", web_app={"url": PUBLIC_URL + "/admin"})])
                nm = esc(((frm.get("first_name", "") + " " + frm.get("last_name", "")).strip()) or "Member")
                if cmd in ("/start", "/app"):
                    txt = (f"✨ <b>Welcome, {nm}</b> ✨\n"
                           f'<tg-emoji emoji-id="{PREMIUM_EMOJI["diamond"]}">💎</tg-emoji> <b>{esc(site_nm)}</b>\n{esc(welcome_txt)}\n\n'
                           f"💰 ব্যালেন্স: <b>{bal_txt}</b>\n👑 Plan: <b>{esc(plan_txt)}</b>\n\n"
                           "👇 নিচের রঙিন বাটনে চাপ দাও — Registration লাগবে না, auto login হয়ে যাবে।")
                else:
                    txt = f"💎 <b>{esc(site_nm)}</b>\n{esc(label)} — বাটনে চাপ দাও 👇"
                tg_send({"chat_id": chat, "text": txt,
                    "parse_mode": "HTML", "reply_markup": {"inline_keyboard": kb}})
        except Exception:
            time.sleep(3)

if __name__ == "__main__":
    c = db(); migrate_legacy_admin(c); c.close()
    threading.Thread(target=bot_loop, daemon=True).start()
    threading.Thread(target=bot_monitor, daemon=True).start()
    threading.Thread(target=lambda: mysql_ensure(), daemon=True).start()
    print(f"HTML Hosting on {PORT}, data {DATA}, bot {'on' if BOT_TOKEN else 'off'}")
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
