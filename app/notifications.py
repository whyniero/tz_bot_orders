from aiogram import Bot
import asyncio
from app.database.queries import get_order, deliver_order
from decimal import Decimal


async def send_order_notification(tg_id, order, bot: Bot) -> None:
  await asyncio.sleep(2)
  
  if not order:
    await bot.send_message(chat_id=tg_id, text=f"Не удалось найти информацию о заказе №{order["id"]}")
    return
    
  text = f"✅ Ваш заказ №{order["id"]} был успешно подтвержден!\n\n"
  f"📦 Состав заказа:\n"
         
  total = sum(Decimal(item["price"]) * item["quantity"] for item in order["items"])
  
  for item in order["items"]:
    text += f"<b>- {item["name"]}</b> x <b>{item["quantity"]}</b> шт., <b>{Decimal(item["price"])} $</b>\n"
  text += f"\n💰 Общая стоимость заказа: <b>{total} $</b>"
  
  await bot.send_message(chat_id=tg_id, text=text, parse_mode="HTML")
  
  
async def cancel_order_notification(tg_id, order_id, bot: Bot, db) -> None:
  order = await get_order(db, order_id)
  
  await asyncio.sleep(2)
  
  if not order:
    await bot.send_message(chat_id=tg_id, text=f"Не удалось найти информацию о заказе №{order["id"]}")
    return
    
  text = f"✅ Ваш заказ №{order["id"]} был отменен!\n\n"
  f"📦 Состав заказа:\n"
         
  total = sum(Decimal(item["price"]) * item["quantity"] for item in order["items"])
  
  for item in order["items"]:
    text += f"<b>- {item["name"]}</b> x <b>{item["quantity"]}</b> шт., <b>{Decimal(item["price"])} $</b>\n"
  text += f"\n💰 Общая стоимость заказа: <b>{total} $</b>"
  
  await bot.send_message(chat_id=tg_id, text=text, parse_mode="HTML")
  
  
async def deliver_order_notification(tg_id, order_id, bot: Bot, db) -> None:
  order = await get_order(db, order_id)
  if order["status"] == "canceled" or order["status"] == "delivered":
    return
  
  await deliver_order(db, order_id=order["id"])
  await asyncio.sleep(5)
  
  if not order:
    await bot.send_message(chat_id=tg_id, text=f"Не удалось найти информацию о заказе №{order["id"]}")
    return
    
  text = f"✅ Ваш заказ №{order["id"]} был успешно доставлен!\n\n"
  f"📦 Состав заказа:\n"
         
  total = sum(Decimal(item["price"]) * item["quantity"] for item in order["items"])
  
  for item in order["items"]:
    text += f"<b>- {item["name"]}</b> x <b>{item["quantity"]}</b> шт., <b>{Decimal(item["price"])} $</b>\n"
  text += f"\n💰 Общая стоимость заказа: <b>{total} $</b>"
  
  await bot.send_message(chat_id=tg_id, text=text, parse_mode="HTML")