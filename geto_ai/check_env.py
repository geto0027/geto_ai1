from dotenv import load_dotenv
import os

load_dotenv(dotenv_path=".env")

print("BOT:", (os.getenv("TELEGRAM_BOT_TOKEN") or "")[:12] + "…")
print("FREE_PLAY_CHAT_ID:", os.getenv("FREE_PLAY_CHAT_ID"))
print("VIP_CHAT_ID:", os.getenv("VIP_CHAT_ID"))
print("LIVE_CHAT_ID:", os.getenv("LIVE_CHAT_ID"))
print("DATA_ROOM_CHAT_ID:", os.getenv("DATA_ROOM_CHAT_ID"))
print("ADMIN_LOGS_CHAT_ID:", os.getenv("ADMIN_LOGS_CHAT_ID"))
print("TEST_ROOM_CHAT_ID:", os.getenv("TEST_ROOM_CHAT_ID"))
print("DATA_TESTING_CHAT_ID:", os.getenv("DATA_TESTING_CHAT_ID"))
print("BUCKET:", os.getenv("BUCKET"))
