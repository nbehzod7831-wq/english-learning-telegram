import os
from pathlib import Path
import shutil
import base64, requests, telebot

bot = telebot.TeleBot(os.environ["TELEGRAM_BOT_TOKEN"])
KEY = os.environ["GEMINI_API_KEY"]
URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-lite-latest:generateContent"
PROMPT = "Barcha tushuntirishlarni o'zbek tilida ber. Faqat oddiy matn yoz."
LANG_NAMES = {"uz": "o'zbek", "ru": "rus", "en": "ingliz"}

def typing(chat):
    bot.send_chat_action(chat, "typing")

def ask(parts, link=False, target_lang="en"):
    name = LANG_NAMES.get(target_lang, "ingliz")
    instruction = (
        f"Sen {name} tilini o'rgatuvchi o'qituvchisan. "
        f"Asosiy o'rganiladigan til: {name}. "
        "Barcha tushuntirish, izoh va grammatik sabablarni o'zbek tilida yoz. "
        "So'z va gaplarni tanlangan o'rganish tilida ber. "
        "Foydalanuvchi yuborgan gapdagi xatolarni tuzat, tarjima va misollar keltir. "
        "Faqat oddiy matn yoz: **, ###, $ ishlatma."
    )
    body = {
        "system_instruction": {"parts": [{"text": instruction}]},
        "contents": [{"parts": parts}]
    }
    if link:
        body["tools"] = [{"url_context": {}}]
    try:
        r = requests.post(
            URL, json=body,
            headers={"x-goog-api-key": KEY},
            timeout=120
        )
        r.raise_for_status()
        parts_out = r.json()["candidates"][0]["content"]["parts"]
        return "".join(x.get("text", "") for x in parts_out) or "Javob chiqmadi."
    except Exception as e:
        print(e)
        return "Xatolik. Birozdan keyin qayta urinib ko'ring."

def send(m, text):
    for i in range(0, len(text), 4000):
        bot.reply_to(m, text[i:i+4000])
import json, os, datetime

# FadeHost doimiy ma'lumotlar papkasi
DATA_DIR = os.environ.get("BOT_DATA_DIR")
if not DATA_DIR:
    DATA_DIR = "/data" if os.path.isdir("/data/app") else os.path.join(os.getcwd(), "data")
os.makedirs(DATA_DIR, exist_ok=True)

def data_path(name):
    destination = os.path.join(DATA_DIR, name)
    source = os.path.join(os.getcwd(), name)
    if os.path.abspath(source) != os.path.abspath(destination):
        if os.path.isfile(source) and not os.path.exists(destination):
            shutil.copy2(source, destination)
    return destination


LANG_FILE = data_path("language.json")
LANG_BUTTONS = {
    "🇺🇿 O‘zbek": "uz",
    "🇷🇺 Русский": "ru",
    "🇬🇧 English": "en"
}

def get_lang(uid):
    try:
        data = json.load(open(LANG_FILE, encoding="utf-8"))
        return data.get(str(uid), "en")
    except Exception:
        return "en"

def set_lang(uid, lang):
    try:
        data = json.load(open(LANG_FILE, encoding="utf-8"))
    except Exception:
        data = {}
    data[str(uid)] = lang
    with open(LANG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def language_keyboard():
    kb = ReplyKeyboardMarkup(
        resize_keyboard=True,
        one_time_keyboard=False,
        is_persistent=True,
        row_width=3
    )
    kb.add(
        KeyboardButton("🇺🇿 O‘zbek"),
        KeyboardButton("🇷🇺 Русский"),
        KeyboardButton("🇬🇧 English")
    )
    return kb


def read_json_safe(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data
    except Exception as e:
        print("JSON O'QISH XATOSI:", path, e)
        corrupt = path + ".corrupt"
        if not os.path.exists(corrupt):
            try:
                shutil.copy2(path, corrupt)
                print("Buzilgan fayl nusxalandi:", corrupt)
            except Exception as copy_error:
                print("ZAXIRA XATOSI:", copy_error)
        return default


def write_json_safe(path, data):
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(temp, path)


def get_owner_id():
    value = os.environ.get("OWNER_ID", "").strip()
    if value:
        return value

    owner_file = Path(__file__).with_name("owner.txt")
    if owner_file.exists():
        return owner_file.read_text().strip()

    raise RuntimeError("OWNER_ID topilmadi: owner.txt fayli ham mavjud emas")

LIMIT = 5

def allowed(m):
    today = str(datetime.date.today())
    data = read_json_safe(data_path("limit.json"), {})
    if not isinstance(data, dict):
        data = {}

    user = str(m.from_user.id)
    entry = data.get(user, [today, 0])

    if (
        not isinstance(entry, list)
        or len(entry) != 2
        or not isinstance(entry[0], str)
        or type(entry[1]) is not int
        or entry[1] < 0
    ):
        entry = [today, 0]

    day, count = entry
    if day != today:
        count = 0

    owner = get_owner_id()
    if user != owner:
        limit = 79 if is_premium(m.from_user.id) else LIMIT
        if count >= limit:
            send(m, "Bugungi limit tugadi. Ertaga keling. Premium: /premium")
            return False

    data[user] = [today, count + 1]

    try:
        write_json_safe(data_path("limit.json"), data)
    except Exception as e:
        print("LIMIT SAQLASH XATOSI:", e)
        send(m, "Tizimda vaqtinchalik xatolik. Birozdan keyin urinib ko'ring.")
        return False

    return True

import time
from telebot.types import LabeledPrice, ReplyKeyboardMarkup, KeyboardButton

def load():
    data = read_json_safe(data_path("premium.json"), {})
    return data if isinstance(data, dict) else {}

def is_premium(uid):
    return load().get(str(uid), {}).get("until", 0) > time.time()


PREMIUM_PLANS = {
    "1": {"title": "1 oy", "days": 30, "stars": 50},
    "3": {"title": "3 oy", "days": 90, "stars": 150},
    "6": {"title": "6 oy", "days": 180, "stars": 300},
    "12": {"title": "12 oy", "days": 365, "stars": 600},
}

def get_premium_plan(payload):
    if payload == "premium30":
        return PREMIUM_PLANS["1"]
    if payload.startswith("premium_"):
        return PREMIUM_PLANS.get(payload.split("_", 1)[1])
    return None

@bot.message_handler(commands=['premium'])
def premium(m):
    markup = InlineKeyboardMarkup(row_width=2)
    for months, plan in PREMIUM_PLANS.items():
        markup.add(InlineKeyboardButton(
            f"{plan['title']} — {plan['stars']} ⭐",
            callback_data=f"buy_premium_{months}"
        ))
    bot.send_message(
        m.chat.id,
        "⭐ Premium tarifini tanlang:\n\n"
        "Barcha tariflarda kuniga 79 ta savol.\n"
        "AI xato qilishi mumkin.",
        reply_markup=markup
    )

@bot.callback_query_handler(func=lambda call: call.data.startswith("buy_premium_"))
def buy_premium_callback(call):
    months = call.data.rsplit("_", 1)[-1]
    plan = PREMIUM_PLANS.get(months)

    if not plan:
        bot.answer_callback_query(call.id, "Tarif topilmadi.")
        return

    bot.answer_callback_query(call.id)
    bot.send_invoice(
        call.message.chat.id,
        title=f"Premium — {plan['title']}",
        description=f"{plan['days']} kun, kuniga 79 savol",
        invoice_payload=f"premium_{months}",
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(f"Premium {plan['title']}", plan["stars"])]
    )

@bot.pre_checkout_query_handler(func=lambda q: True)
def checkout(q):
    plan = get_premium_plan(q.invoice_payload)
    valid = (
        plan is not None
        and q.currency == "XTR"
        and q.total_amount == plan["stars"]
    )

    if not valid:
        bot.answer_pre_checkout_query(
            q.id,
            ok=False,
            error_message="To'lov ma'lumotlari noto'g'ri."
        )
        return

    bot.answer_pre_checkout_query(q.id, ok=True)


@bot.message_handler(content_types=['successful_payment'])
def paid(m):
    payment = m.successful_payment
    plan = get_premium_plan(payment.invoice_payload)

    if (
        plan is None
        or payment.currency != "XTR"
        or payment.total_amount != plan["stars"]
    ):
        send(m, "To'lov ma'lumotlari tasdiqlanmadi. @Behzod78 bilan bog'laning.")
        return

    charge = payment.telegram_payment_charge_id
    if not charge:
        send(m, "To'lov ID raqami topilmadi. @Behzod78 bilan bog'laning.")
        return

    data = load()
    if not isinstance(data, dict):
        data = {}

    processed = data.get("_processed_charges", [])
    if not isinstance(processed, list):
        processed = []

    if charge in processed:
        send(m, "Bu to'lov avval qayta ishlangan. Premium holatingizni tekshiring.")
        return

    user = str(m.from_user.id)
    old = data.get(user, {})
    if not isinstance(old, dict):
        old = {}

    start_time = max(time.time(), old.get("until", 0))
    data[user] = {
        "until": start_time + plan["days"] * 86400,
        "charge": charge,
        "plan": plan["title"]
    }

    processed.append(charge)
    data["_processed_charges"] = processed[-10000:]

    try:
        write_json_safe(data_path("premium.json"), data)
    except Exception as e:
        print("PREMIUM SAQLASH XATOSI:", e)
        send(m, "To'lovni saqlashda xatolik. @Behzod78 bilan bog'laning.")
        return

    try:
        payments = read_json_safe(data_path("payments.json"), [])
        if not isinstance(payments, list):
            payments = []

        if not any(
            isinstance(item, dict) and item.get("charge_id") == charge
            for item in payments
        ):
            payments.append({
                "time": time.time(),
                "user_id": user,
                "amount": payment.total_amount,
                "currency": payment.currency,
                "plan": f"Premium {plan['title']}",
                "charge_id": charge
            })
            write_json_safe(data_path("payments.json"), payments[-5000:])
    except Exception as e:
        print("TO'LOV TARIXINI SAQLASH XATOSI:", e)

    send(m, f"🎉 Premium yoqildi! {plan['title']} davomida kuniga 79 ta savol.")

    try:
        owner = get_owner_id()
        if owner:
            bot.send_message(
                owner,
                f"💰 Yangi Premium: {plan['title']} — {plan['stars']} Stars"
            )
    except Exception as e:
        print("ADMIN XABAR XATOSI:", e)


@bot.message_handler(commands=['paysupport', 'terms'])
def support(m):
    send(
        m,
        "Premium tariflari: 1 oy — 50 Stars, 3 oy — 150 Stars, "
        "6 oy — 300 Stars, 12 oy — 600 Stars. "
        "Barcha tariflarda kuniga 79 savol. "
        "AI xato qilishi mumkin. To'lov muammosi: @Behzod78"
    )

@bot.message_handler(commands=['start'])
def start(m):
    bot.send_message(
        m.chat.id,
        "Assalomu alaykum! O‘rganmoqchi bo‘lgan tilingizni tanlang. "
        "Tushuntirishlar o‘zbek tilida bo‘ladi.",
        reply_markup=language_keyboard()
    )


import re
import time
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# ==============================
# TEST 2.0 - TO'LIQ AI
# ==============================

QUIZ_SESSIONS = {}
QUIZ_SETUP = {}
QUIZ_HISTORY_FILE = data_path("quiz_history.json")
QUIZ_RESULTS_FILE = data_path("quiz_results.json")

QUIZ_LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]

QUIZ_CATEGORIES = {
    "grammar": "Grammar",
    "vocabulary": "Vocabulary",
    "reading": "Reading",
    "mixed": "Mixed Exam"
}

QUIZ_COUNTS = [10, 20, 30]


def normalize_question(q):
    return re.sub(r"[^\w]+", "", q.casefold(), flags=re.UNICODE)


def quiz_menu(stage):
    kb = InlineKeyboardMarkup(row_width=3)

    if stage == "level":
        kb.add(*[
            InlineKeyboardButton(x, callback_data="t2|level|" + x)
            for x in QUIZ_LEVELS
        ])

    elif stage == "category":
        kb.add(
            InlineKeyboardButton("Grammar", callback_data="t2|category|grammar"),
            InlineKeyboardButton("Vocabulary", callback_data="t2|category|vocabulary")
        )
        kb.add(
            InlineKeyboardButton("Reading", callback_data="t2|category|reading"),
            InlineKeyboardButton("Mixed Exam", callback_data="t2|category|mixed")
        )

    elif stage == "count":
        kb.add(*[
            InlineKeyboardButton(
                str(x) + " ta savol",
                callback_data="t2|count|" + str(x)
            )
            for x in QUIZ_COUNTS
        ])

    return kb


def generate_quiz(lang="en", level="A1", category="mixed", count=10):
    if lang not in LANG_NAMES:
        lang = "en"

    if level not in QUIZ_LEVELS:
        raise ValueError("Noto'g'ri daraja")

    if category not in QUIZ_CATEGORIES:
        raise ValueError("Noto'g'ri test turi")

    if count not in QUIZ_COUNTS:
        raise ValueError("Noto'g'ri savollar soni")

    try:
        with open(QUIZ_HISTORY_FILE, encoding="utf-8") as f:
            stored = json.load(f)
    except Exception:
        stored = {}

    if isinstance(stored, dict):
        history = stored.get(lang, [])
    elif isinstance(stored, list):
        history = stored if lang == "en" else []
    else:
        history = []

    if not isinstance(history, list):
        history = []

    old = {
        normalize_question(q)
        for q in history
        if isinstance(q, str)
    }

    questions = []
    batch = set()
    language_name = LANG_NAMES[lang]

    category_name = QUIZ_CATEGORIES[category]

    for attempt in range(6):
        missing = count - len(questions)

        if missing <= 0:
            break

        previous = "\n".join(
            str(x)[:250] for x in history[-100:]
            if isinstance(x, str)
        )

        existing = "\n".join(q[0] for q in questions)

        prompt = f"""
Sen professional English exam savollarini yaratuvchi AI o'qituvchisan.

TEST SOZLAMALARI:
O'rganiladigan til: {language_name}
Daraja: {level}
Test turi: {category_name}
Kerakli yangi savollar: {missing}

TALABLAR:
1. Savollar aynan tanlangan darajaga mos bo'lsin.
2. Har bir savolda 4 ta variant bo'lsin.
3. Faqat bitta javob to'g'ri bo'lsin.
4. Javoblar grammatik va mantiqiy jihatdan tekshirilgan bo'lsin.
5. Savollar oldingi testlardan farq qilsin.
6. Reading testida qisqa matn va uning mazmuniga oid savollar bo'lsin.
7. Tushuntirishlar o'zbek tilida yozilsin.
8. Savollar {language_name} tilida yozilsin.
9. Juda oson yoki darajaga mos bo'lmagan savollar yaratma.
10. Savollarni o'ylab topilgan noto'g'ri grammatik qoidalar bilan izohlamagin.

Faqat JSON massiv qaytar. Markdown ishlatma.

Format:
[
 {{
  "question":"Savol",
  "options":["A","B","C","D"],
  "answer_index":0,
  "explanation":"O'zbek tilida batafsil tushuntirish"
 }}
]

OLDINGI SAVOLLAR:
{previous}

SHU TESTDA ALLAQACHON YARATILGAN SAVOLLAR:
{existing}
"""

        raw = ask(
            [{"text": prompt}],
            target_lang=lang
        )

        a = raw.find("[")
        b = raw.rfind("]")

        if a < 0 or b <= a:
            continue

        try:
            data = json.loads(raw[a:b + 1])
        except Exception:
            continue

        if not isinstance(data, list):
            continue

        for item in data:
            if not isinstance(item, dict):
                continue

            q = item.get("question")
            options = item.get("options")
            right = item.get("answer_index")
            why = item.get("explanation", "")

            if not isinstance(q, str) or not q.strip():
                continue

            if len(q.strip()) > 300:
                continue

            if not isinstance(options, list) or len(options) != 4:
                continue

            if not all(
                isinstance(x, str) and 0 < len(x.strip()) <= 100
                for x in options
            ):
                continue

            if len(set(x.strip().casefold() for x in options)) != 4:
                continue

            if type(right) is not int or right not in range(4):
                continue

            if not isinstance(why, str) or not why.strip():
                continue

            key = normalize_question(q)

            if not key or key in old or key in batch:
                continue

            questions.append((
                q.strip(),
                [x.strip() for x in options],
                right,
                why.strip()[:200]
            ))

            batch.add(key)

            if len(questions) >= count:
                break

    if len(questions) != count:
        raise ValueError(
            f"Faqat {len(questions)}/{count} ta yangi savol yaratildi."
        )

    all_history = stored if isinstance(stored, dict) else {}

    if isinstance(stored, list):
        all_history["en"] = stored

    all_history[lang] = (
        history + [q[0] for q in questions]
    )[-500:]

    temp = QUIZ_HISTORY_FILE + ".tmp"

    with open(temp, "w", encoding="utf-8") as f:
        json.dump(all_history, f, ensure_ascii=False, indent=2)

    os.replace(temp, QUIZ_HISTORY_FILE)

    return questions


def save_quiz_result(uid, session):
    total = len(session["questions"])
    score = session["score"]

    record = {
        "date": datetime.datetime.now().isoformat(),
        "level": session["level"],
        "category": session["category"],
        "lang": session["lang"],
        "score": score,
        "total": total,
        "percent": round(score * 100 / total),
        "wrong": session["wrong"]
    }

    try:
        with open(QUIZ_RESULTS_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}

    if not isinstance(data, dict):
        data = {}

    data.setdefault(str(uid), []).append(record)
    data[str(uid)] = data[str(uid)][-100:]

    temp = QUIZ_RESULTS_FILE + ".tmp"

    with open(temp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    os.replace(temp, QUIZ_RESULTS_FILE)



def send_quiz_analysis(chat_id, session):
    wrong = session.get("wrong", [])

    if not wrong:
        bot.send_message(
            chat_id,
            "🎉 Tabriklaymiz! Sizda xato javob yo'q. Barcha savollarga to'g'ri javob berdingiz!"
        )
        return

    details = ["📝 TEST TAHLILI\n"]

    for i, item in enumerate(wrong, 1):
        details.append(
            f"{i}. {item['question']}\n"
            f"❌ Sizning javobingiz: {item['selected']}\n"
            f"✅ To'g'ri javob: {item['correct']}\n"
            f"💡 Izoh: {item['explanation']}\n"
        )

    report = "\n".join(details)

    for i in range(0, len(report), 3900):
        bot.send_message(chat_id, report[i:i+3900])


def send_quiz_question(chat_id):
    session = QUIZ_SESSIONS.get(chat_id)

    if not session:
        return

    index = session["index"]
    questions = session["questions"]

    if index >= len(questions):
        score = session["score"]
        total = len(questions)
        percent = round(score * 100 / total)

        try:
            save_quiz_result(session["uid"], session)
        except Exception as e:
            print("TEST NATIJASINI SAQLASH XATOSI:", e)

        result = (
            "🏁 TEST YAKUNLANDI!\n\n"
            f"🎓 Daraja: {session['level']}\n"
            f"📚 Yo'nalish: {QUIZ_CATEGORIES[session['category']]}\n"
            f"✅ To'g'ri javob: {score}\n"
            f"❌ Xato javob: {total-score}\n"
            f"📊 Natija: {score}/{total}\n"
            f"🎯 Foiz: {percent}%\n\n"
        )

        if percent >= 90:
            result += "🏆 Ajoyib natija!"
        elif percent >= 70:
            result += "👏 Yaxshi natija!"
        elif percent >= 50:
            result += "💪 Yana biroz mashq qiling!"
        else:
            result += "📖 Ko'proq mashq qilish kerak!"

        bot.send_message(chat_id, result)

        if True:
            kb = InlineKeyboardMarkup(row_width=2)
            kb.add(
                InlineKeyboardButton(
                    "✅ Ha, ko'rish",
                    callback_data="analysis|yes"
                ),
                InlineKeyboardButton(
                    "❌ Yo'q, rahmat",
                    callback_data="analysis|no"
                )
            )

            bot.send_message(
                chat_id,
                "📝 Test tahlilini ko'rishni xohlaysizmi?",
                reply_markup=kb
            )
            session["stage"] = "analysis_choice"
        else:
            bot.send_message(
                chat_id,
                "🎉 Barcha javoblaringiz to'g'ri! Tahlil talab qilinmaydi."
            )
            QUIZ_SESSIONS.pop(chat_id, None)

        return

    q, options, right, why = questions[index]

    try:
        msg = bot.send_poll(
            chat_id,
            f"📚 {index+1}/{len(questions)}. {q}",
            options,
            type="quiz",
            correct_option_id=right,
            explanation=why,
            is_anonymous=False
        )
        session["poll_id"] = msg.poll.id

    except Exception as e:
        print("POLL XATOSI:", e)
        QUIZ_SESSIONS.pop(chat_id, None)
        bot.send_message(
            chat_id,
            "Savol yuborishda xatolik. /test orqali qayta urinib ko'ring."
        )


@bot.callback_query_handler(
    func=lambda c: c.data and c.data.startswith("analysis|")
)
def quiz_analysis_callback(c):
    chat_id = c.message.chat.id
    session = QUIZ_SESSIONS.get(chat_id)

    if not session or session.get("stage") != "analysis_choice":
        bot.answer_callback_query(c.id, "Bu tanlov muddati tugagan.")
        return

    if c.from_user.id != session["uid"]:
        bot.answer_callback_query(c.id, "Bu tugma boshqa foydalanuvchiga tegishli.")
        return

    choice = c.data.split("|")[1]

    if choice == "yes":
        bot.answer_callback_query(c.id, "Tahlil tayyorlanmoqda...")
        send_quiz_analysis(chat_id, session)
    elif choice == "no":
        bot.answer_callback_query(c.id, "Tahlil o'tkazib yuborildi.")
        bot.send_message(chat_id, "👍 Tahlil o'tkazib yuborildi.")

    else:
        bot.answer_callback_query(c.id, "Noto'g'ri tanlov.")
        return

    QUIZ_SESSIONS.pop(chat_id, None)

    bot.send_message(
        chat_id,
        "Yangi test boshlash: /test\n"
        "Natijalar tarixi: /teststats"
    )

@bot.message_handler(commands=['test'])
def test(m):
    if not allowed(m):
        return

    chat_id = m.chat.id

    QUIZ_SETUP[chat_id] = {
        "uid": m.from_user.id,
        "lang": get_lang(m.from_user.id),
        "stage": "level"
    }

    bot.send_message(
        chat_id,
        "🚀 TEST 2.0\n\n1️⃣ Bilim darajangizni tanlang:",
        reply_markup=quiz_menu("level")
    )


@bot.callback_query_handler(
    func=lambda c: c.data and c.data.startswith("t2|")
)
def quiz_setup_callback(c):
    chat_id = c.message.chat.id
    uid = c.from_user.id

    state = QUIZ_SETUP.get(chat_id)

    if not state or state["uid"] != uid:
        bot.answer_callback_query(
            c.id,
            "Bu test sozlamasi boshqa foydalanuvchiga tegishli."
        )
        return

    parts = c.data.split("|")

    if len(parts) != 3:
        bot.answer_callback_query(c.id, "Noto'g'ri tanlov.")
        return

    stage, value = parts[1], parts[2]

    if stage == "level" and value in QUIZ_LEVELS:
        state["level"] = value
        state["stage"] = "category"

        bot.answer_callback_query(c.id)
        bot.edit_message_text(
            "2️⃣ Test yo'nalishini tanlang:",
            chat_id,
            c.message.message_id,
            reply_markup=quiz_menu("category")
        )

    elif stage == "category" and value in QUIZ_CATEGORIES:
        state["category"] = value
        state["stage"] = "count"

        bot.answer_callback_query(c.id)
        bot.edit_message_text(
            "3️⃣ Savollar sonini tanlang:",
            chat_id,
            c.message.message_id,
            reply_markup=quiz_menu("count")
        )

    elif stage == "count" and value in ("10", "20", "30"):
        state["count"] = int(value)

        bot.answer_callback_query(c.id, "Test tayyorlanmoqda...")

        bot.edit_message_text(
            "🤖 Gemini AI savollar tayyorlamoqda. Iltimos, kuting...",
            chat_id,
            c.message.message_id
        )

        try:
            bot.send_chat_action(chat_id, "typing")

            questions = generate_quiz(
                state["lang"],
                state["level"],
                state["category"],
                state["count"]
            )

            QUIZ_SESSIONS[chat_id] = {
                "uid": uid,
                "lang": state["lang"],
                "level": state["level"],
                "category": state["category"],
                "questions": questions,
                "index": 0,
                "score": 0,
                "poll_id": None,
                "wrong": []
            }

            QUIZ_SETUP.pop(chat_id, None)

            bot.send_message(
                chat_id,
                "✅ Test tayyor!\n"
                f"📚 {state['level']} | "
                f"{QUIZ_CATEGORIES[state['category']]}\n"
                f"📝 {state['count']} ta savol\n\n"
                "Omad tilayman!"
            )

            send_quiz_question(chat_id)

        except Exception as e:
            print("TEST 2.0 XATOSI:", e)
            QUIZ_SETUP.pop(chat_id, None)

            bot.send_message(
                chat_id,
                "❌ Test yaratishda xatolik yuz berdi.\n"
                "Birozdan keyin /test orqali qayta urinib ko'ring."
            )

    else:
        bot.answer_callback_query(c.id, "Noto'g'ri tanlov.")


@bot.poll_answer_handler()
def quiz_answer(answer):
    for chat_id, session in list(QUIZ_SESSIONS.items()):
        if session.get("poll_id") == answer.poll_id:
            break
    else:
        return

    if answer.user.id != session["uid"]:
        return

    index = session["index"]

    if index >= len(session["questions"]):
        return

    q = session["questions"][index]
    selected_id = answer.option_ids[0] if answer.option_ids else -1

    if selected_id == q[2]:
        session["score"] += 1
    else:
        selected = (
            q[1][selected_id]
            if 0 <= selected_id < len(q[1])
            else "Javob berilmadi"
        )

        session["wrong"].append({
            "question": q[0],
            "selected": selected,
            "correct": q[1][q[2]],
            "explanation": q[3]
        })

    session["index"] += 1
    session["poll_id"] = None

    send_quiz_question(chat_id)


@bot.message_handler(commands=['teststats'])
def quiz_stats(m):
    try:
        with open(QUIZ_RESULTS_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}

    rows = data.get(str(m.from_user.id), [])

    if not rows:
        send(m, "📊 Hozircha test natijalari mavjud emas.")
        return

    recent = rows[-5:][::-1]

    total_tests = len(rows)
    avg = round(
        sum(x.get("percent", 0) for x in rows) / total_tests
    )

    text = [
        "📊 TEST NATIJALARI",
        f"📝 Jami testlar: {total_tests}",
        f"🎯 O'rtacha natija: {avg}%",
        "",
        "OXIRGI TESTLAR:"
    ]

    for item in recent:
        text.append(
            f"• {item['level']} | "
            f"{item['score']}/{item['total']} | "
            f"{item['percent']}%"
        )

    send(m, "\n".join(text))


@bot.message_handler(commands=['myid'])
def myid(m):
    send(m, str(m.chat.id))

@bot.message_handler(commands=['royxat'])
def royxat(m):
    if str(m.chat.id) != get_owner_id():
        return
    rows = [uid + " - " + time.strftime("%d.%m.%Y", time.localtime(v["until"])) + " gacha"
            for uid, v in load().items() if v["until"] > time.time()]
    send(m, "\n".join(rows) or "Hozircha Premium yo'q")

@bot.message_handler(func=lambda m: m.content_type == "text" and m.text in LANG_BUTTONS)
def choose_language(m):
    lang = LANG_BUTTONS[m.text]
    set_lang(m.from_user.id, lang)
    names = {"uz": "O‘zbek tili", "ru": "Rus tili", "en": "Ingliz tili"}
    bot.send_message(
        m.chat.id,
        f"✅ Tanlandi: {names[lang]}\\nEndi shu tilda dars va testlar olasiz. "
        "Tushuntirishlar o‘zbekcha bo‘ladi.",
        reply_markup=language_keyboard()
    )

@bot.message_handler(content_types=['photo'])
def photo(m):
    if not allowed(m):
        return
    f = bot.get_file(m.photo[-1].file_id)
    img = base64.b64encode(bot.download_file(f.file_path)).decode()
    lang = get_lang(m.from_user.id)
    send(m, ask([
        {"text": m.caption or "Rasmdagi matnni tanlangan o‘rganish tiliga mos tushuntir."},
        {"inline_data": {"mime_type": "image/jpeg", "data": img}}
    ], target_lang=lang))

@bot.message_handler(content_types=['text'])
def text(m):
    if not allowed(m):
        return
    typing(m.chat.id)
    send(m, ask([{"text": m.text}], "http" in m.text, get_lang(m.from_user.id)))

from admin_panel import start_admin_panel
start_admin_panel()

print("Bot ishga tushdi...")
bot.infinity_polling()
