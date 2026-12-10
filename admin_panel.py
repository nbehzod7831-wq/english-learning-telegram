import os
import json
import time
import hmac
import secrets
import threading
import datetime
from pathlib import Path

from flask import Flask, request, session, redirect, render_template_string
from waitress import serve

DATA_DIR = os.environ.get("BOT_DATA_DIR")
if not DATA_DIR:
    DATA_DIR = "/data" if os.path.isdir("/data/app") else os.path.join(os.getcwd(), "data")

Path(DATA_DIR).mkdir(parents=True, exist_ok=True)

def file_path(name):
    return os.path.join(DATA_DIR, name)

def read_json(name, default):
    try:
        with open(file_path(name), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default

def write_json(name, data):
    path = file_path(name)
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(temp, path)

app = Flask(__name__)
app.secret_key = os.environ.get("ADMIN_SESSION_SECRET") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="Lax"
)

LOGIN_HTML = """
<!doctype html>
<html lang="uz"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>English Tutor — Admin</title>
<style>
body{font-family:Arial;background:#101827;color:white;display:grid;place-items:center;min-height:90vh}
form{background:#1e293b;padding:28px;border-radius:16px;width:min(330px,85vw)}
input,button{box-sizing:border-box;width:100%;padding:13px;margin-top:12px;border:0;border-radius:9px}
button{background:#38bdf8;color:#082f49;font-weight:bold}
p{color:#fca5a5}
</style>
<form method="post">
<h2>🔐 Admin panel</h2>
<p>{{ error }}</p>
<input type="hidden" name="csrf" value="{{ csrf }}">
<input type="password" name="password" placeholder="Admin paroli" required>
<button>Kirish</button>
</form>
</html>
"""

DASH_HTML = """
<!doctype html>
<html lang="uz"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>English Tutor Admin</title>
<style>
body{font-family:Arial;background:#101827;color:#e5e7eb;margin:0;padding:18px}
main{max-width:1050px;margin:auto}
header,.stats,.panel{background:#1e293b;padding:18px;border-radius:14px;margin-bottom:15px}
.stats{display:flex;gap:12px;flex-wrap:wrap}
.stat{background:#334155;padding:15px;border-radius:10px;flex:1;min-width:120px}
input,button{padding:10px;border:0;border-radius:7px;margin:4px}
button{background:#38bdf8;color:#082f49;font-weight:bold}
table{width:100%;border-collapse:collapse;background:#1e293b}
td,th{padding:10px;border-bottom:1px solid #475569;text-align:left}
small{color:#94a3b8}
a{color:#7dd3fc}
</style>
<main>
<header>
<h2>🎓 English Tutor — Admin</h2>
<form method="post" action="/logout">
<input type="hidden" name="csrf" value="{{ csrf }}">
<button>Chiqish</button>
</form>
</header>

<section class="stats">
<div class="stat">👥 Foydalanuvchilar<br><h2>{{ total }}</h2></div>
<div class="stat">⭐ Premium<br><h2>{{ premium_count }}</h2></div>
<div class="stat">💬 Bugungi savollar<br><h2>{{ questions }}</h2></div>
<div class="stat">💳 To'lovlar<br><h2>{{ payment_count }}</h2></div>
<div class="stat">⭐ Jami tushum<br><h2>{{ total_stars }} Stars</h2></div>
</section>

<section class="panel">
<h3>⭐ Premium boshqaruvi</h3>
<form method="post" action="/premium">
<input type="hidden" name="csrf" value="{{ csrf }}">
<input name="user_id" placeholder="Telegram user ID" required>
<input name="days" type="number" min="1" max="365" value="30">
<button name="action" value="grant">Premium berish</button>
<button name="action" value="revoke">Premiumni bekor qilish</button>
</form>
<p><small>Premium muddati kunlarda belgilanadi. Faqat to‘g‘ri Telegram ID kiriting.</small></p>
</section>

<section class="panel">
<h3>💳 Oxirgi to'lovlar</h3>
<table>
<tr><th>Sana</th><th>Telegram ID</th><th>Tarif</th><th>Summa</th></tr>
{% for p in recent_payments %}
<tr>
<td>{{ p.date_text }}</td>
<td>{{ p.user_id }}</td>
<td>{{ p.plan }}</td>
<td>{{ p.amount }} {{ p.currency }}</td>
</tr>
{% else %}
<tr><td colspan="4">Hozircha to'lovlar yo'q.</td></tr>
{% endfor %}
</table>
</section>

<section class="panel">
<h3>👥 Foydalanuvchilar</h3>
<form method="get">
<input name="q" placeholder="ID bo‘yicha qidirish" value="{{ query }}">
<button>Qidirish</button>
</form>
<table>
<tr><th>Telegram ID</th><th>Holat</th><th>Premium muddati</th><th>Bugungi savol</th></tr>
{% for u in users %}
<tr>
<td>{{ u.id }}</td>
<td>{{ u.status }}</td>
<td>{{ u.until }}</td>
<td>{{ u.used }}</td>
</tr>
{% endfor %}
</table>
</section>
</main>
</html>
"""

def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(24)
    return session["csrf"]

def valid_csrf():
    return hmac.compare_digest(
        str(request.form.get("csrf", "")),
        str(session.get("csrf", ""))
    )

@app.get("/health")
def health():
    return "Admin panel ishlayapti"

@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""
    if request.method == "POST":
        if not valid_csrf():
            error = "So‘rov tasdiqlanmadi. Sahifani yangilang."
        else:
            password = os.environ.get("ADMIN_PASSWORD", "")
            entered = request.form.get("password", "")
            if not password:
                error = "FadeHost’da ADMIN_PASSWORD sozlanmagan."
            elif hmac.compare_digest(entered, password):
                session.clear()
                session["logged_in"] = True
                session["csrf"] = secrets.token_urlsafe(24)
                return redirect("/")
            else:
                error = "Parol noto‘g‘ri."
    return render_template_string(LOGIN_HTML, error=error, csrf=csrf_token())

@app.post("/logout")
def logout():
    if not session.get("logged_in") or not valid_csrf():
        return "Ruxsat yo‘q", 403
    session.clear()
    return redirect("/login")

@app.get("/")
def dashboard():
    if not session.get("logged_in"):
        return redirect("/login")

    limits = read_json("limit.json", {})
    premium = read_json("premium.json", {})
    results = read_json("quiz_results.json", {})
    payments = read_json("payments.json", [])

    if not isinstance(payments, list):
        payments = []

    if not isinstance(limits, dict):
        limits = {}
    if not isinstance(premium, dict):
        premium = {}
    if not isinstance(results, dict):
        results = {}

    ids = set(limits) | set(premium) | set(results)
    ids.discard("_processed_charges")

    valid_payments = [
        item for item in payments
        if isinstance(item, dict)
    ]
    payment_count = len(valid_payments)
    total_stars = sum(
        item.get("amount", 0)
        for item in valid_payments
        if item.get("currency") == "XTR"
        and isinstance(item.get("amount"), (int, float))
    )
    recent_payments = sorted(
        valid_payments,
        key=lambda item: item.get("time", 0),
        reverse=True
    )[:20]

    for item in recent_payments:
        try:
            item["date_text"] = datetime.datetime.fromtimestamp(
                float(item.get("time", 0))
            ).strftime("%d.%m.%Y %H:%M")
        except (ValueError, TypeError, OSError):
            item["date_text"] = "Noma'lum"

    now = time.time()
    today = str(datetime.date.today())
    query = request.args.get("q", "").strip()

    users = []
    premium_count = 0
    questions = 0

    for uid in sorted(ids):
        entry = limits.get(uid, [today, 0])
        used = 0
        if isinstance(entry, list) and len(entry) == 2 and entry[0] == today:
            if type(entry[1]) is int:
                used = max(0, entry[1])
        questions += used

        item = premium.get(uid, {})
        until = item.get("until", 0) if isinstance(item, dict) else 0
        active = isinstance(until, (int, float)) and until > now

        if active:
            premium_count += 1
            expiry = datetime.datetime.fromtimestamp(until).strftime("%d.%m.%Y")
        else:
            expiry = "—"

        if query and query not in uid:
            continue

        users.append({
            "id": uid,
            "status": "Premium" if active else "Free",
            "until": expiry,
            "used": used
        })

    return render_template_string(
        DASH_HTML,
        total=len(ids),
        premium_count=premium_count,
        questions=questions,
        payment_count=payment_count,
        total_stars=total_stars,
        recent_payments=recent_payments,
        users=users,
        query=query,
        csrf=csrf_token()
    )

@app.post("/premium")
def manage_premium():
    if not session.get("logged_in") or not valid_csrf():
        return "Ruxsat yo‘q", 403

    uid = request.form.get("user_id", "").strip()
    action = request.form.get("action", "")

    if not uid.isdigit() or len(uid) > 25:
        return "Telegram ID noto‘g‘ri", 400

    data = read_json("premium.json", {})
    if not isinstance(data, dict):
        data = {}

    if action == "grant":
        try:
            days = int(request.form.get("days", "30"))
        except ValueError:
            return "Kun soni noto‘g‘ri", 400

        if not 1 <= days <= 365:
            return "Kun 1 dan 365 gacha bo‘lishi kerak", 400

        old = data.get(uid, {})
        old_until = old.get("until", 0) if isinstance(old, dict) else 0
        if not isinstance(old_until, (int, float)):
            old_until = 0

        data[uid] = {"until": max(time.time(), old_until) + days * 86400}

    elif action == "revoke":
        data[uid] = {"until": 0}
    else:
        return "Noto‘g‘ri amal", 400

    write_json("premium.json", data)

    audit = read_json("admin_audit.json", [])
    if not isinstance(audit, list):
        audit = []
    audit.append({
        "time": datetime.datetime.now().isoformat(),
        "user_id": uid,
        "action": action
    })
    write_json("admin_audit.json", audit[-1000:])

    return redirect("/")

def start_admin_panel():
    if not os.environ.get("ADMIN_PASSWORD"):
        print("[ADMIN] ADMIN_PASSWORD yo‘q — panel hozircha ishga tushmaydi.")
        return

    port = int(os.environ.get("PORT", "8080"))

    def run_server():
        print("[ADMIN] Veb panel portda ishga tushmoqda:", port)
        serve(app, host="0.0.0.0", port=port)

    threading.Thread(target=run_server, daemon=True).start()
