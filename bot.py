import os
import json
import asyncio
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.enums import ParseMode
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
CHANNEL_ID = os.getenv("CHANNEL_ID")

bot = Bot(token=TOKEN)
dp = Dispatcher()

LANG_PRICES = {
    "🇺🇿 O'zbekcha": {"currency": "so'm", "rate": 1, "symbol": ""},
    "🇬🇧 English": {"currency": "USD", "rate": 0.000079, "symbol": "$"},
    "🇷🇺 Русский": {"currency": "₽", "rate": 0.007, "symbol": "₽"},
    "🇹🇷 Türkçe": {"currency": "₺", "rate": 0.00045, "symbol": "₺"},
}

user_languages = {}

# --- Start ---
@dp.message(Command("start"))
async def start(message: types.Message):
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🇺🇿 O'zbekcha"), KeyboardButton(text="🇬🇧 English")],
            [KeyboardButton(text="🇷🇺 Русский"), KeyboardButton(text="🇹🇷 Türkçe")]
        ],
        resize_keyboard=True
    )
    await message.answer("Tilni tanlang / Choose language:", reply_markup=keyboard)

# --- Til tanlanganda ---
@dp.message(F.text.in_(LANG_PRICES.keys()))
async def language_selected(message: types.Message):
    user_languages[message.from_user.id] = message.text
    await message.answer("📢 Botdan foydalanish uchun kanalga obuna bo‘ling:",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🔗 Kanalga qo‘shilish", url=f"https://t.me/{CHANNEL_ID[1:]}")],
                [InlineKeyboardButton(text="✅ Tekshirish", callback_data="check_sub")]
            ]
        )
    )

# --- Obuna tekshirish ---
@dp.callback_query(F.data == "check_sub")
async def check_sub(callback: types.CallbackQuery):
    user_status = await bot.get_chat_member(CHANNEL_ID, callback.from_user.id)
    if user_status.status in ["member", "administrator", "creator"]:
        await callback.message.answer("✅ Siz obuna bo‘lgansiz!\nEndi dizayn kodini yuboring (masalan: 1, 2, 3...)")
    else:
        await callback.message.answer("❌ Avval kanalga obuna bo‘ling.")
    await callback.answer()

# --- Kod yuborilganda ---
@dp.message(F.text.regexp(r"^\d+$"))
async def get_code(message: types.Message):
    code = message.text
    lang = user_languages.get(message.from_user.id, "🇺🇿 O'zbekcha")
    rate_info = LANG_PRICES[lang]

    image_path = f"images/{code}.jpg"
    file_path = f"files/{code}.cdr"

    if not os.path.exists(image_path):
        await message.answer("❌ Bunday kodli dizayn topilmadi.")
        return

    # Narx olish
    if os.path.exists("prices.json"):
        with open("prices.json", "r", encoding="utf-8") as f:
            prices = json.load(f)
        price_uzs = prices.get(code, 50000)
    else:
        price_uzs = 50000

    price_converted = int(price_uzs * rate_info["rate"])
    price_text = f"{price_converted:,}{rate_info['symbol']} {rate_info['currency']}"

    # Watermark
    os.makedirs("temp", exist_ok=True)
    send_path = f"temp/{code}_{message.from_user.id}.jpg"
    with Image.open(image_path).convert("RGBA") as base:
        if os.path.exists("watermark.png"):
            wm = Image.open("watermark.png").convert("RGBA")
            wm = wm.resize((int(base.width * 0.5), int(base.height * 0.5)))
            wm.putalpha(100)
            base.alpha_composite(wm, (int(base.width * 0.25), int(base.height * 0.25)))
        draw = ImageDraw.Draw(base)
        draw.text((10, base.height - 25), f"ID:{message.from_user.id}", fill=(255, 255, 255, 180))
        base.convert("RGB").save(send_path, "JPEG")

    caption = (
        f"Siz {code}-raqamli dizaynni tanladingiz.\n"
        f"💰 Narxi: {price_text}\n"
        f"💳 To‘lov uchun karta: 4916 9903 0452 7309"
    )
    await message.answer_photo(photo=types.FSInputFile(send_path), caption=caption)

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ To‘lov qildim", callback_data=f"paid_{code}")],
            [InlineKeyboardButton(text="👨‍💻 Adminga murojaat", url="https://t.me/SizUchun17")]
        ]
    )
    await message.answer("To‘lovni amalga oshirgach tugmani bosing 👇", reply_markup=keyboard)

# --- To‘lov tasdiqlash ---
@dp.callback_query(F.data.startswith("paid_"))
async def payment_check(callback: types.CallbackQuery):
    code = callback.data.split("_")[1]
    user = callback.from_user
    await bot.send_message(
        ADMIN_ID,
        f"💳 @{user.username or user.first_name} ({user.id}) {code}-kodli dizayn uchun to‘lov qildi.\n✅ Tasdiqlaysizmi?",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="✅ Tasdiqlayman", callback_data=f"confirm_{user.id}_{code}")],
                [InlineKeyboardButton(text="❌ Rad etaman", callback_data=f"reject_{user.id}")]
            ]
        )
    )
    await callback.message.answer("🕐 To‘lov adminga yuborildi, iltimos kuting.")
    await callback.answer()

# --- Admin tasdiqlasa ---
@dp.callback_query(F.data.startswith("confirm_"))
async def confirm_payment(callback: types.CallbackQuery):
    _, user_id, code = callback.data.split("_")
    user_id = int(user_id)
    file_path = f"files/{code}.cdr"

    # Savdoni yozamiz
    sale = {
        "user_id": user_id,
        "code": code,
        "amount": 50000,
        "date": datetime.now().isoformat()
    }
    sales = []
    if os.path.exists("sales.json"):
        with open("sales.json", "r", encoding="utf-8") as f:
            sales = json.load(f)
    sales.append(sale)
    with open("sales.json", "w", encoding="utf-8") as f:
        json.dump(sales, f, ensure_ascii=False, indent=2)

    # 10ta xariddan so‘ng bonus
    user_sales = [s for s in sales if s["user_id"] == user_id]
    if len(user_sales) % 10 == 0:
        await bot.send_message(user_id, "🎁 Siz 10 ta dizayn sotib oldingiz. 11-fayl bepul!")
        bonus_file = "files/BONUS.cdr"
        if os.path.exists(bonus_file):
            await bot.send_document(chat_id=user_id, document=types.FSInputFile(bonus_file))

    if os.path.exists(file_path):
        await bot.send_document(chat_id=user_id, document=types.FSInputFile(file_path))
        await bot.send_message(chat_id=user_id, text="✅ Xaridingiz uchun rahmat!")
        await callback.answer("✅ Fayl yuborildi.")
    else:
        await callback.answer("❌ Fayl topilmadi.")

# --- Admin rad etsa ---
@dp.callback_query(F.data.startswith("reject_"))
async def reject_payment(callback: types.CallbackQuery):
    _, user_id = callback.data.split("_")
    await bot.send_message(chat_id=int(user_id), text="❌ To‘lov rad etildi. Adminga yozing: @SizUchun17")
    await callback.answer("Rad etildi 🚫")

# --- Railway uchun ishga tushirish ---
async def main():
    print("🤖 Bot ishga tushdi (Railway rejimi)...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())