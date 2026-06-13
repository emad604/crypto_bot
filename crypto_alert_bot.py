import json
import asyncio
import aiohttp
from datetime import datetime
import os

BOT_TOKEN = "8516279480:AAGuTuB9lTKAtPMhlYJ-kElrXSVoLyWj6Og"
CHAT_ID = "76873824"

ALERTS_FILE = "alerts.json"
CHECK_INTERVAL = 60

def load_alerts():
    if os.path.exists(ALERTS_FILE):
        with open(ALERTS_FILE, "r") as f:
            return json.load(f)
    return []

def save_alerts(alerts):
    with open(ALERTS_FILE, "w") as f:
        json.dump(alerts, f, ensure_ascii=False, indent=2)

async def get_last_closed_candle(symbol, interval):
    url = "https://api.binance.com/api/v3/klines"
    params = {"symbol": symbol.upper() + "USDT", "interval": interval, "limit": 2}
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params) as resp:
            data = await resp.json()
            if isinstance(data, list) and len(data) >= 2:
                return float(data[0][4])
            return None

async def send_telegram(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {"chat_id": CHAT_ID, "text": text, "parse_mode": "HTML"}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload) as resp:
                result = await resp.json()
                print("Send result:", result)
    except Exception as e:
        print("Send error:", e)

async def handle_message(message):
    text = message.get("text", "").strip()
    print("Got message:", text)

    if text == "/start":
        await send_telegram(
            "سلام! ربات الارم کریپتو امادست.\n\n"
            "دستورات:\n"
            "/add اضافه کردن الارم\n"
            "/list لیست الارم ها\n"
            "/delete حذف الارم\n"
            "/help راهنما"
        )
    elif text == "/help":
        await send_telegram(
            "فرمت الارم:\nSYMBOL PRICE DIRECTION TIMEFRAME\n\n"
            "مثال:\nBTC 95000 below 1h\nETH 3500 above 4h\n\n"
            "تایم فریم ها: 15m / 1h / 4h / 1d"
        )
    elif text == "/add":
        await send_telegram(
            "الارم جدید:\n\n"
            "به این فرمت بنویس:\nSYMBOL PRICE DIRECTION TIMEFRAME\n\n"
            "مثال:\nBTC 95000 below 1h\nSOL 150 above 4h"
        )
    elif text == "/list":
        alerts = load_alerts()
        if not alerts:
            await send_telegram("هیچ الارم فعالی نداری.")
        else:
            msg = "الارم های فعال:\n\n"
            for i, a in enumerate(alerts):
                d = "زیر" if a["direction"] == "below" else "بالای"
                msg += f"{i+1}. {a['symbol']} - {d} {a['price']} - {a['timeframe']}\n"
            await send_telegram(msg)
    elif text == "/delete":
        alerts = load_alerts()
        if not alerts:
            await send_telegram("هیچ الارمی نداری.")
        else:
            msg = "کدوم رو حذف کنم؟\n\n"
            for i, a in enumerate(alerts):
                d = "زیر" if a["direction"] == "below" else "بالای"
                msg += f"{i+1}. {a['symbol']} - {d} {a['price']} - {a['timeframe']}\n"
            msg += "\nشماره بنویس مثلا: /del_1"
            await send_telegram(msg)
    elif text.startswith("/del_"):
        try:
            idx = int(text.replace("/del_", "")) - 1
            alerts = load_alerts()
            if 0 <= idx < len(alerts):
                removed = alerts.pop(idx)
                save_alerts(alerts)
                await send_telegram(f"الارم {removed['symbol']} حذف شد.")
            else:
                await send_telegram("شماره اشتباهه.")
        except:
            await send_telegram("فرمت اشتباهه.")
    else:
        parts = text.upper().split()
        if len(parts) == 4:
            symbol, price_str, direction, timeframe = parts
            direction = direction.lower()
            timeframe = timeframe.lower()
            if direction not in ["above", "below"]:
                await send_telegram("direction باید above یا below باشه.")
                return
            if timeframe not in ["15m", "1h", "4h", "1d"]:
                await send_telegram("تایم فریم باید 15m یا 1h یا 4h یا 1d باشه.")
                return
            try:
                price = float(price_str)
            except:
                await send_telegram("قیمت اشتباهه.")
                return
            alerts = load_alerts()
            alerts.append({"symbol": symbol.replace("USDT",""), "price": price, "direction": direction, "timeframe": timeframe, "triggered": False})
            save_alerts(alerts)
            d = "زیر" if direction == "below" else "بالای"
            await send_telegram(f"الارم ثبت شد!\n{symbol} - {d} {price} - {timeframe}")
        else:
            await send_telegram("متوجه نشدم.\n/add برای الارم جدید")

async def check_alerts():
    while True:
        alerts = load_alerts()
        changed = False
        for alert in alerts:
            if alert.get("triggered"):
                continue
            try:
                price = await get_last_closed_candle(alert["symbol"], alert["timeframe"])
                if price is None:
                    continue
                triggered = (alert["direction"] == "below" and price < alert["price"]) or (alert["direction"] == "above" and price > alert["price"])
                if triggered:
                    d = "زیر" if alert["direction"] == "below" else "بالای"
                    await send_telegram(f"الارم فعال شد!\n{alert['symbol']}/USDT\nقیمت: {price}\nشرط: {d} {alert['price']}\nتایم فریم: {alert['timeframe']}\nبرو چک کن!")
                    alert["triggered"] = True
                    changed = True
            except Exception as e:
                print(f"Error: {e}")
        if changed:
            save_alerts(alerts)
        await asyncio.sleep(CHECK_INTERVAL)

async def poll_updates():
    offset = 0
    while True:
        try:
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"
            params = {"offset": offset, "timeout": 30}
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=35)) as resp:
                    data = await resp.json()
                    for update in data.get("result", []):
                        offset = update["update_id"] + 1
                        if "message" in update:
                            await handle_message(update["message"])
        except Exception as e:
            print(f"Polling error: {e}")
            await asyncio.sleep(5)

async def main():
    print("ربات شروع به کار کرد...")
    await send_telegram("ربات روشن شد! بنویس /start")
    await asyncio.gather(poll_updates(), check_alerts())

if __name__ == "__main__":
    asyncio.run(main())
