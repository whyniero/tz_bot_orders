from aiogram.types import (ReplyKeyboardMarkup, InlineKeyboardMarkup,
                           KeyboardButton, InlineKeyboardButton,)
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder

from app.database.queries import (get_categories, get_products_by_cat,
                                  get_cart, get_cart_product,
                                  get_orders, get_history_orders)
from decimal import Decimal

# Главная клава
main = ReplyKeyboardMarkup(keyboard=[
  [KeyboardButton(text='📃 Меню'), KeyboardButton(text='🛒 Корзина')],
  [KeyboardButton(text='🛍 Мои заказы'), KeyboardButton(text='📚 История заказов')],
], resize_keyboard=True)


async def categories(db):
  items = await get_categories(db)
  keyboard = InlineKeyboardBuilder()
  
  if not items: return None
  
  for item in items:
    keyboard.add(InlineKeyboardButton(text=item["name"], callback_data=f'category_{item["id"]}'))
  return keyboard.adjust(2).as_markup()

async def products(db, cat_id):
  items = await get_products_by_cat(db, cat_id)
  if not items: return None
  
  keyboard = InlineKeyboardBuilder()
  
  for item in items:
    keyboard.add(InlineKeyboardButton(text=item["name"], callback_data=f'product_{item["id"]}'))
  keyboard.add(InlineKeyboardButton(text='⬅ Назад', callback_data='categories'))
  return keyboard.adjust(2).as_markup()

async def cart(db, user_id: int) -> InlineKeyboardMarkup | None:
  items = await get_cart(db, user_id)
  if not items: return None
  
  keyboard = InlineKeyboardBuilder()
  
  total = 0

  for item in items:
    total += Decimal(item["price"]) * item["quantity"]
    keyboard.add(InlineKeyboardButton(text=item["name"], callback_data=f'cart_product_{item["id"]}'))
    
  keyboard.row(InlineKeyboardButton(text="💸 Оформить заказ", callback_data=f'place_order_{user_id}_{total}'))
  keyboard.row(
    InlineKeyboardButton(text=f'💰 Общая сумма: {total} $', callback_data='noop')
  )
  return keyboard.adjust(2).as_markup()


async def cart_product(db, user_id: int, product_id: int) -> InlineKeyboardMarkup | None:
  in_cart = await get_cart_product(db, user_id, product_id)

  if in_cart:
    return InlineKeyboardMarkup(inline_keyboard=[
          [InlineKeyboardButton(text='❌ Убрать из корзины', callback_data=f'remove_from_cart_{product_id}')],
          [InlineKeyboardButton(text='-', callback_data=f'update_quantity_{product_id}_minus'), InlineKeyboardButton(text='+', callback_data=f'update_quantity_{product_id}_plus')],
          [InlineKeyboardButton(text='⬅ Назад', callback_data='cart_back')]
    ])
     
  else:
    return InlineKeyboardMarkup(inline_keyboard=[
          [InlineKeyboardButton(text='🛒 В корзину', callback_data=f'add_to_cart_{product_id}')],
          [InlineKeyboardButton(text='⬅ Назад', callback_data='cart_back')]
    ])


async def orders(db, user_id):
  items = await get_orders(db, user_id)
  keyboard = InlineKeyboardBuilder()
  
  if not items: return None
  
  for item in items:
    if item["status"] == "canceled" or item["status"] == "delivered":
      continue
    keyboard.add(InlineKeyboardButton(text=f"Заказ №{item["id"]}", callback_data=f'order_{item["id"]}'))
  return keyboard.adjust(2).as_markup()

def order(order_id: int) -> InlineKeyboardMarkup:
  keyboard = InlineKeyboardMarkup(inline_keyboard=[
  [InlineKeyboardButton(text='Отменить', callback_data=f'cancel_order_{order_id}')],
  [InlineKeyboardButton(text='⬅ Назад', callback_data='orders_back')],
  ])
  return keyboard

async def history_orders(db, user_id):
  items = await get_history_orders(db, user_id)
  keyboard = InlineKeyboardBuilder()
  
  if not items: return None
  
  for item in items:
    keyboard.add(InlineKeyboardButton(text=f"Заказ №{item["id"]}", callback_data=f'history_order_{item["id"]}'))
  return keyboard.adjust(2).as_markup()

history_order = InlineKeyboardMarkup(inline_keyboard=[
  [InlineKeyboardButton(text='⬅ Назад', callback_data='history_back')],
])