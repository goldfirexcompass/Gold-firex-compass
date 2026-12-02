
import os
import asyncio
import yfinance as yf
import pandas as pd
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

def get_data(symbol, interval, period):
    df = yf.download(
        symbol, interval=interval, period=period,
        progress=False, auto_adjust=True
    )
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return df.dropna()

def analyze():
    symbol = "XAUUSD=X"

    m5 = get_data(symbol, "5m", "5d")
    h1 = get_data(symbol, "60m", "60d")

    if len(m5) < 30 or len(h1) < 60:
        return "داده کافی برای تحلیل دریافت نشد."

    h1["EMA20"] = h1["Close"].ewm(span=20).mean()
    h1["EMA50"] = h1["Close"].ewm(span=50).mean()

    h4 = h1.resample("4h").agg({
        "Open": "first",
        "High": "max",
        "Low": "min",
        "Close": "last"
    }).dropna()

    h4["EMA20"] = h4["Close"].ewm(span=20).mean()
    h4["EMA50"] = h4["Close"].ewm(span=50).mean()

    up1 = h1.Close.iloc[-1] > h1.EMA20.iloc[-1] > h1.EMA50.iloc[-1]
    down1 = h1.Close.iloc[-1] < h1.EMA20.iloc[-1] < h1.EMA50.iloc[-1]

    up4 = h4.Close.iloc[-1] > h4.EMA20.iloc[-1] > h4.EMA50.iloc[-1]
    down4 = h4.Close.iloc[-1] < h4.EMA20.iloc[-1] < h4.EMA50.iloc[-1]

    price = float(m5.Close.iloc[-1])
    previous = float(m5.Close.iloc[-2])
    high = float(m5.High.iloc[-2])
    low = float(m5.Low.iloc[-2])

    m5["TR"] = (
        m5.High - m5.Low
    ).combine(
        abs(m5.High - m5.Close.shift()), max
    ).combine(
        abs(m5.Low - m5.Close.shift()), max
    )
    atr = float(m5.TR.rolling(14).mean().iloc[-1])

    if atr <= 0 or pd.isna(atr):
        return "محاسبه نوسان بازار ممکن نشد."

    direction = "خنثی"
    if up1 and up4:
        direction = "صعودی"
    elif down1 and down4:
        direction = "نزولی"

    recent_high = float(h1.High.iloc[-21:-1].max())
    recent_low = float(h1.Low.iloc[-21:-1].min())

    breakout = "شکست جدید تأیید نشد"
    pullback = "پولبک مشخصی تأیید نشد"

    if h1.Close.iloc[-1] > recent_high:
        breakout = "موج شکست صعودی"
    elif h1.Close.iloc[-1] < recent_low:
        breakout = "موج شکست نزولی"
    elif up1 and h1.Low.iloc[-1] <= h1.EMA20.iloc[-1]:
        pullback = "احتمال پولبک صعودی"
    elif down1 and h1.High.iloc[-1] >= h1.EMA20.iloc[-1]:
        pullback = "احتمال پولبک نزولی"

    signal = "فعلاً بدون ورود"

    if direction == "صعودی" and price > high and price > previous:
        signal = "خرید BUY"
    elif direction == "نزولی" and price < low and price < previous:
        signal = "فروش SELL"

    result = [
        "🔥 GOLD FIREX COMPASS",
        f"قیمت طلا: {price:.2f}",
        f"روند 4 ساعته: {'صعودی' if up4 else 'نزولی' if down4 else 'نامشخص'}",
        f"روند 1 ساعته: {'صعودی' if up1 else 'نزولی' if down1 else 'نامشخص'}",
        f"جهت اصلی: {direction}",
        f"موج: {breakout}",
        f"پولبک: {pullback}",
        f"سیگنال 5 دقیقه: {signal}"
    ]

    if signal in ["خرید BUY", "فروش SELL"]:
        buy = signal == "خرید BUY"
        sl = price - 1.5 * atr if buy else price + 1.5 * atr
        t1 = price + atr if buy else price - atr
        t2 = price + 2 * atr if buy else price - 2 * atr
        t3 = price + 3 * atr if buy else price - 3 * atr

        result += [
            f"حد ضرر: {sl:.2f}",
            f"هدف 1: {t1:.2f}",
            f"هدف 2: {t2:.2f}",
            f"هدف 3: {t3:.2f}"
        ]

    result.append("⚠️ تحلیل آزمایشی است؛ قبل از معامله بررسی شود.")
    return "\n".join(result)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🔥 Gold Firex Compass فعال شد\n\n"
        "/gold - تحلیل طلا\n"
        "/analyze - تحلیل کامل\n"
        "/chart - درخواست به روزرسانی تحلیل"
    )

async def gold(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        answer = await asyncio.to_thread(analyze)
        await update.message.reply_text(answer)
    except Exception as e:
        await update.message.reply_text(f"خطا در دریافت داده: {e}")

async def chart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await gold(update, context)

def main():
    if not TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN تنظیم نشده است.")

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("gold", gold))
    app.add_handler(CommandHandler("analyze", gold))
    app.add_handler(CommandHandler("chart", chart))
    app.run_polling()

if __name__ == "__main__":
    main()
