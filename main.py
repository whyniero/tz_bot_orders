from os import getenv
from dotenv import load_dotenv
import logging
import uvicorn
from contextlib import asynccontextmanager

from fastapi import FastAPI
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.types import Update

from app.handlers import router
from app.database.connection import create_pool

load_dotenv()

TOKEN = getenv('TOKEN')
NGROK_TUNNEL_URL = getenv('NGROK_TUNNEL_URL')

WEBHOOK_PATH = f"/bot/{TOKEN}"
WEBHOOK_URL = f"{NGROK_TUNNEL_URL}{WEBHOOK_PATH}"

dp = Dispatcher()
bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))

@asynccontextmanager
async def lifespan(app: FastAPI):
  # Код, который выполняется при запуске приложения
  try:
    pool = await create_pool()
    dp['db'] = pool
    await bot.set_webhook(url=WEBHOOK_URL)
    logging.info("Webhook установлен.")
  except Exception as e:
    logging.exception(f"Ошибка при запуске: {e}")
    
  # Точка, откуда начинают принимаься запросы
  yield
    
  # Код, который выполняется при завершении приложения
  pool = dp.get("db")
  if pool:
    pool.close()
    await pool.wait_closed()
    logging.info("Пул соединений с БД закрыт.")
        
  await bot.delete_webhook()
  logging.info("Webhook удален.")

app = FastAPI(lifespan=lifespan)

dp.include_router(router)

@app.post(WEBHOOK_PATH)
async def bot_webhook(update: dict):
  telegram_update = Update.model_validate(update, context={"bot": bot})
  await dp.feed_update(bot, telegram_update)
  return {"message": "ok"}

@app.get("/")
async def root():
  return {"message": "FastAPI server is running and ready for bot updates."}

if __name__ == "__main__":
  logging.basicConfig(level=logging.INFO)
  uvicorn.run(app, host="0.0.0.0", port=8080)