import os
import random
import sqlite3
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

TOKEN = os.environ.get("TOKEN")

conn = sqlite3.connect("game_bot.db", check_same_thread=False)
cur = conn.cursor()
cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    name TEXT,
    stars INTEGER DEFAULT 50,
    last_daily TEXT
)
""")
conn.commit()

def get_user(user_id, name):
    cur.execute("SELECT user_id, name, stars, last_daily FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    if not row:
        cur.execute("INSERT INTO users (user_id, name, stars, last_daily) VALUES (?, ?, 50, NULL)", (user_id, name))
        conn.commit()
        return (user_id, name, 50, None)
    return row

def add_stars(user_id, delta):
    cur.execute("UPDATE users SET stars = MAX(0, stars + ?) WHERE user_id = ?", (delta, user_id))
    conn.commit()
    cur.execute("SELECT stars FROM users WHERE user_id = ?", (user_id,))
    return cur.fetchone()[0]

def main_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎲 لعبة التخمين (رهان 10)", callback_data="play_guess")],
        [InlineKeyboardButton("🎁 هدية يومية", callback_data="daily"),
         InlineKeyboardButton("⭐ رصيدي", callback_data="balance")],
        [InlineKeyboardButton("🏆 المتصدرين", callback_data="top")]
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    _, _, stars, _ = get_user(user.id, user.first_name or "لاعب")
    text = (
        f"أهلاً {user.first_name}! 🎮\n"
        f"رصيدك الحالي: *{stars} نجمة وهمية* ⭐\n\n"
        "⚠️ ملاحظة: هذه النجوم نقاط تسلية داخل البوت فقط وليست نجوم تليجرام حقيقية.\n"
        "اختار من الأزرار تحت وابدأ اللعب:"
    )
    await update.message.reply_text(text, reply_markup=main_menu(), parse_mode="Markdown")

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = query.from_user
    _, _, stars, last_daily = get_user(user.id, user.first_name or "لاعب")

    if query.data == "balance":
        await query.edit_message_text(f"⭐ رصيدك الحالي: *{stars} نجمة وهمية*", reply_markup=main_menu(), parse_mode="Markdown")

    elif query.data == "daily":
        now = datetime.utcnow()
        if last_daily:
            last_dt = datetime.fromisoformat(last_daily)
            if now - last_dt < timedelta(hours=24):
                rem = timedelta(hours=24) - (now - last_dt)
                hrs = int(rem.total_seconds() // 3600)
                await query.edit_message_text(f"⏳ الهدية اليومية متاحة بعد حوالي {hrs} ساعة.", reply_markup=main_menu())
                return
        new_stars = add_stars(user.id, 25)
        cur.execute("UPDATE users SET last_daily = ? WHERE user_id = ?", (now.isoformat(), user.id))
        conn.commit()
        await query.edit_message_text(f"🎁 مبروك! أخدت +25 نجمة وهمية. رصيدك الآن: *{new_stars}*", reply_markup=main_menu(), parse_mode="Markdown")

    elif query.data == "play_guess":
        if stars < 10:
            await query.edit_message_text("❌ رصيدك أقل من 10 نجوم. خد الهدية اليومية الأول!", reply_markup=main_menu())
            return
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("1", callback_data="guess_1"),
            InlineKeyboardButton("2", callback_data="guess_2"),
            InlineKeyboardButton("3", callback_data="guess_3"),
        ]])
        await query.edit_message_text("🎲 اختر رقم من 1 لـ 3 (لو صح تكسب +20، لو غلط تخسر -10):", reply_markup=kb)

    elif query.data.startswith("guess_"):
        pick = int(query.data.split("_")[1])
        secret = random.randint(1, 3)
        if pick == secret:
            new_stars = add_stars(user.id, 20)
            msg = f"🎉 صح! الرقم كان {secret}. كسبت +20 نجمة! رصيدك: *{new_stars}*"
        else:
            new_stars = add_stars(user.id, -10)
            msg = f"😅 للأسف الرقم كان {secret}. خسرت -10 نجوم. رصيدك: *{new_stars}*"
        await query.edit_message_text(msg, reply_markup=main_menu(), parse_mode="Markdown")

    elif query.data == "top":
        cur.execute("SELECT name, stars FROM users ORDER BY stars DESC LIMIT 10")
        rows = cur.fetchall()
        lines = [f"{i+1}. {name} — {st} ⭐" for i, (name, st) in enumerate(rows)]
        await query.edit_message_text("🏆 *أعلى 10 لاعبين:*\n\n" + "\n".join(lines), reply_markup=main_menu(), parse_mode="Markdown")

def main():
    if not TOKEN:
        raise RuntimeError("Missing TOKEN environment variable")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(buttons))
    app.run_polling()

if __name__ == "__main__":
    main()
                              
