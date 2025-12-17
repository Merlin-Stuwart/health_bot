from fastapi import FastAPI
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
from db import conn, cur
from config import BOT_TOKEN
from health_logic import calculate_targets
from groq_client import analyze_food_text
from datetime import date
import threading

app = FastAPI(title="Health Bot (Groq AI)")
bot = ApplicationBuilder().token(BOT_TOKEN).build()

# ---------------- START ----------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Welcome to Health Bot\n"
        "Use /help to see all commands"
    )

# ---------------- HELP ----------------
async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 Commands List\n\n"
        "/setup – Setup profile\n"
        "/status – View targets\n"
        "/today – Today summary\n"
        "/undo – Remove last food\n"
        "/history – Last 7 days summary\n"
        "/reset – Reset all data\n\n"
        "🍽 Log food by typing:\n"
        "1 egg\n1 bowl rice\nchicken curry"
    )

# ---------------- SETUP ----------------
async def setup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    context.user_data["step"] = "height"
    await update.message.reply_text("Height (cm)?")

# ---------------- HANDLE TEXT ----------------
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text.strip()
    step = context.user_data.get("step")

    # ---------- FOOD MODE ----------
    if not step:
        cur.execute(
            "SELECT target_calories FROM user_profile WHERE user_id=%s",
            (user_id,)
        )
        row = cur.fetchone()
        if not row:
            await update.message.reply_text("❗ Run /setup first")
            return

        target = row["target_calories"]
        nutrition = analyze_food_text(text)
        today = date.today()

        cur.execute("""
            INSERT INTO food_log
            (user_id, food_text, calories, protein, carbs, fat, log_date)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (
            user_id, text,
            nutrition["cal"], nutrition["protein"],
            nutrition["carbs"], nutrition["fat"], today
        ))
        conn.commit()

        await today_summary(update, context)
        return

    # ---------- SETUP MODE ----------
    try:
        if step == "height":
            context.user_data["height"] = int(text)
            context.user_data["step"] = "weight"
            await update.message.reply_text("Weight (kg)?")

        elif step == "weight":
            context.user_data["weight"] = float(text)
            context.user_data["step"] = "age"
            await update.message.reply_text("Age?")

        elif step == "age":
            context.user_data["age"] = int(text)
            context.user_data["step"] = "gender"
            await update.message.reply_text("Gender (male/female)?")

        elif step == "gender":
            context.user_data["gender"] = text.lower()
            context.user_data["step"] = "goal"
            await update.message.reply_text("Goal weight (kg)?")

        elif step == "goal":
            h = context.user_data["height"]
            w = context.user_data["weight"]
            a = context.user_data["age"]
            g = context.user_data["gender"]
            goal = float(text)

            target, protein = calculate_targets(h, w, a, g)

            cur.execute("""
                REPLACE INTO user_profile
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            """, (user_id, h, w, a, g, goal, target, protein))
            conn.commit()

            context.user_data.clear()
            await update.message.reply_text(
                f"✅ Profile saved\n"
                f"🎯 Calories: {target}\n"
                f"💪 Protein: {protein} g"
            )
    except:
        await update.message.reply_text("❌ Invalid input")

# ---------------- TODAY SUMMARY ----------------
async def today_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    today = date.today()

    cur.execute(
        "SELECT target_calories FROM user_profile WHERE user_id=%s",
        (user_id,)
    )
    row = cur.fetchone()
    if not row:
        await update.message.reply_text("Run /setup first")
        return

    target = row["target_calories"]

    cur.execute("""
        SELECT food_text, calories
        FROM food_log
        WHERE user_id=%s AND log_date=%s
    """, (user_id, today))
    foods = cur.fetchall()

    if not foods:
        await update.message.reply_text("No food logged today")
        return

    total = sum(f["calories"] for f in foods)
    remaining = target - total

    msg = "📅 Today Food Summary\n\n"
    for f in foods:
        msg += f"🍽 {f['food_text']} – {f['calories']} kcal\n"

    msg += "\n--------------------\n"
    msg += f"🎯 Target: {target} kcal\n"
    msg += f"🔥 Consumed: {total} kcal\n"
    msg += f"✅ Remaining: {remaining} kcal"

    await update.message.reply_text(msg)

# ---------------- UNDO LAST ----------------
async def undo_last(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    today = date.today()

    cur.execute("""
        SELECT id, food_text, calories
        FROM food_log
        WHERE user_id=%s AND log_date=%s
        ORDER BY id DESC
        LIMIT 1
    """, (user_id, today))

    row = cur.fetchone()
    if not row:
        await update.message.reply_text("Nothing to undo today")
        return

    cur.execute("DELETE FROM food_log WHERE id=%s", (row["id"],))
    conn.commit()

    await update.message.reply_text(
        f"❌ Removed:\n{row['food_text']} ({row['calories']} kcal)"
    )

# ---------------- HISTORY ----------------
async def history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    cur.execute("""
        SELECT log_date, SUM(calories) AS total
        FROM food_log
        WHERE user_id=%s
        GROUP BY log_date
        ORDER BY log_date DESC
        LIMIT 7
    """, (user_id,))
    rows = cur.fetchall()

    if not rows:
        await update.message.reply_text("No history available")
        return

    msg = "📅 Last 7 Days Summary\n\n"
    for r in rows:
        msg += f"{r['log_date']}: {r['total']} kcal\n"

    await update.message.reply_text(msg)

# ---------------- STATUS ----------------
async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    cur.execute("SELECT * FROM user_profile WHERE user_id=%s", (user_id,))
    row = cur.fetchone()
    if not row:
        await update.message.reply_text("Run /setup first")
        return

    await update.message.reply_text(
        f"📊 Profile\n\n"
        f"Calories target: {row['target_calories']} kcal\n"
        f"Protein target: {row['protein']} g"
    )

# ---------------- RESET ----------------
async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    cur.execute("DELETE FROM food_log WHERE user_id=%s", (user_id,))
    cur.execute("DELETE FROM user_profile WHERE user_id=%s", (user_id,))
    conn.commit()
    context.user_data.clear()
    await update.message.reply_text("♻️ All data reset. Run /setup again.")

# ---------------- HANDLERS ----------------
bot.add_handler(CommandHandler("start", start))
bot.add_handler(CommandHandler("help", help_cmd))
bot.add_handler(CommandHandler("setup", setup))
bot.add_handler(CommandHandler("status", status))
bot.add_handler(CommandHandler("today", today_summary))
bot.add_handler(CommandHandler("undo", undo_last))
bot.add_handler(CommandHandler("history", history))
bot.add_handler(CommandHandler("reset", reset))
bot.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

# ---------------- START BOT ----------------
def start_bot():
    bot.run_polling()

@app.on_event("startup")
def startup():
    t = threading.Thread(target=start_bot)
    t.daemon = True
    t.start()

@app.get("/")
def root():
    return {"status": "Health Bot running"}
