from dotenv import load_dotenv
import os, requests, datetime

load_dotenv(".env")

def send(chat_env, text):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ[chat_env]
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    r = requests.post(url, json={"chat_id": chat_id, "text": text}, timeout=15)
    r.raise_for_status()
    return r.json()

msg = f"✅ Bot live test @ {datetime.datetime.now().isoformat(timespec='seconds')}"
print(send("TEST_ROOM_CHAT_ID", msg))
