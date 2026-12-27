import asyncio, logging, os, html
from aiogram import Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import Message
from dotenv import load_dotenv
from database import Database
from hyperliquid_api import HyperliquidAPI
from monitor import WhaleMonitor

load_dotenv()
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
BOT_TOKEN = os.getenv("BOT_TOKEN", "9085773777:AAH7W8r9liwWR8zXPXld8wtDheTTsU7K1Bk").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "1045035429"))
POLL_SECONDS = int(os.getenv("POLL_SECONDS", "20"))
if not BOT_TOKEN:
    raise RuntimeError("Укажите BOT_TOKEN в .env")
if not ADMIN_ID:
    raise RuntimeError("Укажите ADMIN_ID в .env")

db = Database(os.getenv("DB_PATH", "whale_ai.sqlite3"))
api = HyperliquidAPI(os.getenv("HL_INFO_URL", "https://api.hyperliquid.xyz/info"))
bot = Bot(BOT_TOKEN)
dp = Dispatcher()

def is_admin(message: Message) -> bool:
    return message.from_user and message.from_user.id == ADMIN_ID

@dp.message(Command("start"))
async def start(message: Message):
    if not is_admin(message):
        await message.answer("WHALE AI работает в режиме личного доступа.")
        return
    await message.answer(
        "🐳 <b>WHALE AI запущен</b>\n\n"
        "Открытие: от $5 000\nУвеличение: от $500\n"
        "Плечо: все доступные значения\n\n"
        "<b>Команды</b>\n"
        "/addwallet 0x... [название] — добавить кошелёк\n"
        "/delwallet 0x... — удалить кошелёк\n"
        "/wallets — список кошельков\n"
        "/status — состояние мониторинга\n"
        "/history [0x...] — последние события",
        parse_mode="HTML")

@dp.message(Command("addwallet"))
async def addwallet(message: Message):
    if not is_admin(message): return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 2:
        await message.answer("Формат: /addwallet 0xАдрес [название]"); return
    address = parts[1].lower()
    if not (address.startswith("0x") and len(address) == 42):
        await message.answer("Неверный формат адреса. Нужен адрес 0x из 42 символов."); return
    label = parts[2] if len(parts) > 2 else address[:8] + "…" + address[-5:]
    db.add_wallet(address, label)
    await message.answer(f"✅ Добавлен кошелёк <code>{html.escape(label)}</code>\n{address}", parse_mode="HTML")

@dp.message(Command("delwallet"))
async def delwallet(message: Message):
    if not is_admin(message): return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2:
        await message.answer("Формат: /delwallet 0xАдрес"); return
    db.remove_wallet(parts[1].lower())
    await message.answer("Кошелёк удалён из наблюдения.")

@dp.message(Command("wallets"))
async def wallets(message: Message):
    if not is_admin(message): return
    rows = db.wallets()
    if not rows:
        await message.answer("Список пуст. Добавь адрес командой /addwallet 0x..."); return
    body = "\n".join(f"• <b>{html.escape(label)}</b> — <code>{addr}</code>" for addr, label in rows)
    await message.answer("🐳 <b>Наблюдаемые кошельки</b>\n\n" + body, parse_mode="HTML")

@dp.message(Command("status"))
async def status(message: Message):
    if not is_admin(message): return
    await message.answer(f"Мониторинг активен.\nКошельков: {len(db.wallets())}\nПорог открытия: $5 000\nПорог увеличения: $500\nИнтервал: {POLL_SECONDS} сек.")

@dp.message(Command("history"))
async def history(message: Message):
    if not is_admin(message): return
    parts = (message.text or "").split(maxsplit=1)
    rows = db.history(parts[1].lower() if len(parts) > 1 else None, 12)
    if not rows:
        await message.answer("История пока пуста."); return
    lines = []
    for ts, addr, label, coin, event, side, value, lev, pnl in rows:
        lines.append(f"<b>{event} {side} {coin}</b> · ${value:,.0f}\n{html.escape(label)} · {lev or 'плечо н/д'} · PnL {pnl or 'н/д'}\n<code>{addr}</code>")
    await message.answer("📚 <b>Последние события</b>\n\n" + "\n\n".join(lines), parse_mode="HTML")

async def main():
    monitor = WhaleMonitor(api, db, bot, ADMIN_ID, POLL_SECONDS)
    task = asyncio.create_task(monitor.run())
    try:
        await dp.start_polling(bot)
    finally:
        task.cancel()
        await api.close()
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
