from aiogram import Router, F
from aiogram.filters import CommandStart, StateFilter
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import InputMediaPhoto 
from aiogram.exceptions import TelegramBadRequest
from app.database.queries import (add_user, get_user_by_tg_id,
                                  get_product, get_cart_product,
                                  update_quantity, get_cart,
                                  add_to_cart, remove_from_cart,
                                  create_order, get_order, cancel_order)

from app.notifications import (send_order_notification, cancel_order_notification,
                               deliver_order_notification)

import app.keyboards as kb
from decimal import Decimal
import asyncio

router = Router()

class TGStates(StatesGroup):
  category_id = State()
  is_order_agreed = State()
  order_id_state = State()

@router.message(CommandStart())
async def cmd_start(message: Message, db):
  tg_id = message.from_user.id
  user = await get_user_by_tg_id(db, tg_id)
  if not user:
    username = message.from_user.first_name
    await add_user(db, username, tg_id)
  await message.reply('Что хотите открыть?', reply_markup=kb.main)

# Меню
@router.callback_query(F.data == 'categories')
@router.message(F.text == '📃 Меню')
async def show_categories(update: Message | CallbackQuery, state: FSMContext, db) -> None:
  if isinstance(update, Message):
    await update.reply('Выберите категорию:', reply_markup=await kb.categories(db))
  else:
    await state.set_state(TGStates.category_id)
    await update.message.edit_text('Выберите категорию:', reply_markup=await kb.categories(db))
    

# Дочерние элементы меню
  
@router.callback_query(F.data.startswith("category_"))
async def show_products(callback: CallbackQuery, state: FSMContext, db) -> None:
  if callback.data == "category_back":
    data = await state.get_data()
    category_id = data.get("category_id")
    await callback.message.edit_text('Выберите товар:', reply_markup=await kb.products(db, category_id))
  else:
    await state.clear()
    cat_id = int(callback.data.split("_")[-1])
    await state.update_data(category_id=cat_id)
    await callback.message.edit_text('Выберите товар:', reply_markup=await kb.products(db, cat_id))

# Отображение выбранного продукта
@router.callback_query(F.data.startswith("product_"))
async def show_product(callback: CallbackQuery, db) -> None:
  tg_id = callback.from_user.id
  user_id = await get_user_by_tg_id(db, tg_id)
  product_id = int(callback.data.split("_")[-1])
  product = await get_product(db, product_id)
  
  if not product:
    await callback.answer("Товар не найден", show_alert=True)
    return
  
  media = InputMediaPhoto(
    media=product["img"],
    caption=f'Товар: <b>{product["name"]}</b>\nЦена: <b>{product["price"]} $</b>'
    )
    
  await callback.message.edit_media(
    media=media,
    reply_markup=await kb.cart_product(db, user_id, product_id)
  )
  
# Корзина и дочерние элементы
@router.message(F.text == '🛒 Корзина')
async def show_cart(message: Message, db) -> None:
  tg_id = message.from_user.id
  user_id = await get_user_by_tg_id(db, tg_id)
  markup = await kb.cart(db, user_id)
  if not markup:
    await message.reply('Ваша корзина пуста. Для ее заполнения перейдите в 📃 Меню')
    return
  await message.reply('🛒 Ваша корзина:', reply_markup=markup)

@router.callback_query(F.data == "cart_back")
async def show_cart(callback: CallbackQuery, db) -> None:
  tg_id = callback.from_user.id
  user_id = await get_user_by_tg_id(db, tg_id)
  markup = await kb.cart(db, user_id)
  await callback.message.delete()
  if not markup:
    await callback.message.answer('Ваша корзина пуста. Для ее заполнения перейдите в 📃 Меню')
    return
  await callback.message.answer('Ваша корзина:', reply_markup=markup)
  
@router.callback_query(F.data.startswith("cart_product_"))
async def show_cart_product(callback: CallbackQuery, db):
  tg_id = callback.from_user.id
  user_id = await get_user_by_tg_id(db, tg_id)
  cart_product_id = int(callback.data.split("_")[-1])
  
  cart_product = await get_cart_product(db, user_id, cart_product_id)
  
  if not cart_product:
    await callback.answer("Товар не найден в корзине", show_alert=True)
    return
  
  quantity = cart_product["quantity"] or 1
  final_price = Decimal(cart_product["price"]) * quantity
  
  media = InputMediaPhoto(
    media=cart_product["img"],
    caption=f'Товар: {cart_product["name"]}\n'
    f'Цена: {cart_product["price"]} $\n'
    f'Количество: {quantity}\n\n'
    f'Общая стоимость: {final_price} $',
    )
    
  
  await callback.message.edit_media(
    media=media,
    reply_markup=await kb.cart_product(db, user_id, cart_product_id)
  )
  
@router.callback_query(F.data.startswith("update_quantity"))
async def update_cart_product(callback: CallbackQuery, db):
  tg_id = callback.from_user.id
  user_id = await get_user_by_tg_id(db, tg_id)
  cart_product_id = int(callback.data.split("_")[-2])
  
  cart_product = await get_cart_product(db, user_id, cart_product_id)
  
  if not cart_product:
    await callback.answer("Товар не найден в корзине", show_alert=True)
    return
  
  current_quantity = cart_product["quantity"]
  action = callback.data.split("_")[-1]
  
  new_quantity = current_quantity
  if action == "plus":
    new_quantity += 1
  elif action == "minus":
    new_quantity -= 1
  
  if new_quantity <= 0:
    await remove_from_cart(db, user_id, cart_product_id)
    await callback.message.delete()

    cart_markup = await kb.cart(db, user_id)
    if cart_markup:
      await callback.message.answer('Ваша корзина:', reply_markup=cart_markup)
    else:
      await callback.message.answer('Ваша корзина пуста. Для ее заполнения перейдите в 📃 Меню')
    return
  

  await update_quantity(db, user_id, cart_product_id, new_quantity)

  updated_cart_product = await get_cart_product(db, user_id, cart_product_id)
  
  if not updated_cart_product:
    await callback.answer("Ошибка при обновлении. Пожалуйста, попробуйте снова.", show_alert=True)
    return
  
  price_decimal = Decimal(updated_cart_product["price"])
  quantity_decimal = Decimal(updated_cart_product["quantity"])
  final_price = price_decimal * quantity_decimal
  new_markup = await kb.cart_product(db, user_id, cart_product_id)

  media = InputMediaPhoto(
    media=updated_cart_product["img"],
    caption=f'Товар: {updated_cart_product["name"]}\n'
            f'Цена: {updated_cart_product["price"]} $\n'
            f'Количество: {updated_cart_product["quantity"]}\n\n'
            f'Общая стоимость: {final_price} $',
  )
  
  try:
    await callback.message.edit_media(media=media, reply_markup=new_markup)
  except TelegramBadRequest as e:
    if "message is not modified" in str(e):
      pass # Игнорируем эту ошибку
    else:
      raise e
          
  await callback.answer()
  
  
@router.callback_query(F.data.startswith("add_to_cart_"))
async def add_product_to_cart(callback: CallbackQuery, db):
  tg_id = callback.from_user.id
  user_id = await get_user_by_tg_id(db, tg_id)
  product_id = int(callback.data.split("_")[-1])
  await add_to_cart(db, user_id, product_id)
  cart_product = await get_cart_product(db, user_id, product_id)
  if not cart_product:
    await callback.answer("Товар не найден в корзине", show_alert=True)
    return
  # Расчёты делаем с Decimal
  price_decimal = Decimal(cart_product["price"])
  quantity_decimal = Decimal(cart_product["quantity"])
  final_price = price_decimal * quantity_decimal
  media = InputMediaPhoto(
            media=cart_product["img"],
            caption=f'Товар: {cart_product["name"]}\n'
                    f'Цена: {cart_product["price"]} $\n'
                    f'Количество: {cart_product["quantity"]}\n\n'
                    f'Общая стоимость: {final_price} $',
  )

  try:
    await callback.message.edit_media(
        media=media,
        reply_markup=await kb.cart_product(db, user_id, product_id)
    )
  except TelegramBadRequest as e:
    if "message is not modified" in str(e):
      pass
    else:
      raise e
  
  await callback.answer()


@router.callback_query(F.data.startswith("remove_from_cart_"))
async def remove_product_from_cart(callback: CallbackQuery, db):
  tg_id = callback.from_user.id
  user_id = await get_user_by_tg_id(db, tg_id)

  product_id =int(callback.data.split("_")[-1])
  await remove_from_cart(db, user_id, product_id)

  product = await get_product(db, product_id)
  
  if not product:
    await callback.answer("Товар не найден", show_alert=True)
    return
  
  media = InputMediaPhoto(
    media=product["img"],
    caption= f'Товар: {product["name"]}\n'
    f'Цена: {product["price"]} $\n',
  )

  await callback.message.edit_media(
    media=media,
    reply_markup=await kb.cart_product(db, user_id, product_id)
  )


@router.callback_query(F.data.startswith("place_order_"))
async def agree_order(callback: CallbackQuery, state: FSMContext, db):
  user_id = int(callback.data.split("_")[-2])
  total_price = Decimal(callback.data.split("_")[-1])
  
  cart_items = await get_cart(db, user_id)
  if not cart_items:
    await callback.message.edit_text("Ваша корзина пуста.")
    return
  
  await state.set_state(TGStates.is_order_agreed)
    
  order_details = "\n".join([f"<b>- {item['name']}</b> x <b>{item['quantity']}</b> шт., <b>{Decimal(item['price']) * item['quantity']}</b> $"
                             for item in cart_items])
  
  await callback.message.edit_text(
    f"❗<b>Вы уверены, что хотите оформить заказ?</b>❗"
    "\n❗<i>Для подтверждения заказа введите <b>ДА</b></i>❗"
    "\n\nℹ Детали заказа:"
    f"\n{order_details}"
    f"\n\n💰 Общая стоимость заказа: <b>{total_price} $</b>"
    
  )
          
        

@router.message(StateFilter(TGStates.is_order_agreed))
async def place_order(message: Message, state: FSMContext, db) -> None:
  await state.update_data(is_order_agreed=message.text)
  try:
    data = await state.get_data()
    
    if data.get("is_order_agreed") == "ДА":
      tg_id = message.from_user.id
      user_id = await get_user_by_tg_id(db, tg_id)
      
      cart_items = await get_cart(db, user_id)
      total_price = sum(Decimal(item['price']) * item['quantity'] for item in cart_items)
      order = await create_order(db, total_price, user_id)
      
      await message.answer("✅ Ваш заказ успешно создан! Ожидайте его подтверждения")
      
      await state.clear()
      
      await send_order_notification(
        tg_id=tg_id,
        order=order,
        bot=message.bot,
      )
      
      await deliver_order_notification(
        tg_id=tg_id,
        order_id=order["id"],
        bot=message.bot,
        db=db
      )
    else:
      await state.clear()
      await message.answer("Заказ был отменен")
  except ValueError as e:
    await message.reply(f"Ошибка: {e}")
    return
  except Exception as e:
    await message.reply(f"Не удалось оформить заказ. Пожалуйста, попробуйте позже. Ошибка: {e}")
    return
  
# Отмена заказа  
@router.callback_query(F.data.startswith("cancel_order_"))
async def agree_to_cancel_order(callback: CallbackQuery, state: FSMContext, db) -> None:
  order_id = int(callback.data.split("_")[-1])
  
  order = await get_order(db, order_id)
  if not order:
    await callback.message.edit_text("Заказа не существует")
    return
  
  await state.set_state(TGStates.order_id_state)
  await state.update_data(order_id_state=order_id)
    

  order_details = "\n".join([f"<b>- {item['name']}</b> x <b>{item['quantity']}</b> шт., <b>{Decimal(item["price"]) * item["quantity"]}</b> $"
                             for item in order["items"]])
  
  await callback.message.edit_text(
    f"❗<b>Вы уверены, что хотите ОТМЕНИТЬ заказ?</b>❗"
    "\n❗<i>Для подтверждения отмены введите <b>ДА</b></i>❗"
    "\n\n📦 Состав заказа:"
    f"\n{order_details}"
    f"\n\n💰 Общая стоимость заказа: <b>{order['total_price']} $</b>"
    
  )

@router.message(StateFilter(TGStates.order_id_state))
async def cancel_agreed_order(message: Message, state: FSMContext, db) -> None:
  try:
    data = await state.get_data()
    order_id = int(data.get("order_id_state"))
    
    if order_id and message.text == "ДА":
      
      await cancel_order(db, order_id)
      await message.answer("▶ Ваш заказ в процессе отмены!")
      
      await state.clear()
      
      
      asyncio.create_task(
        cancel_order_notification(
          tg_id=message.from_user.id,
          order_id=order_id,
          bot=message.bot,
          db=db
          )
        )
      return
    else:
      await state.clear()
      await message.answer("❌ Заказ не был отменен")
  except ValueError as e:
    await message.reply(f"❗ Ошибка: {e}")
    return
  except Exception as e:
    await message.reply(f"❗ Не удалось отменить заказ. Пожалуйста, попробуйте позже. Ошибка: {e}")
    return
        
# Активные заказы пользователя
@router.message(F.text == '🛍 Мои заказы')
async def show_orders(message: Message, db) -> None:
  tg_id = message.from_user.id
  user_id = await get_user_by_tg_id(db, tg_id)
  
  markup = await kb.orders(db, user_id)
  
  if not markup:
    await message.answer('Нет активных заказов')
    return
  
  await message.answer('🚚 Ваши активные заказы:', reply_markup=markup)

# Возвращение к моим заказам из вкладки определенного заказа
@router.callback_query(F.data == 'orders_back')
async def show_orders_back(callback: CallbackQuery, db):
  tg_id = callback.from_user.id
  user_id = await get_user_by_tg_id(db, tg_id)
  
  markup = await kb.orders(db, user_id)
  
  if not markup:
    await callback.message.edit_text('Нет активных заказов')
    return
  
  await callback.message.edit_text('🚚 Ваши активные заказы:', reply_markup=markup)
  
  
@router.callback_query(F.data.startswith('order_'))
async def show_order(callback: CallbackQuery, db):
  try:
    order_id = int(callback.data.split('_')[-1])
  except (ValueError, IndexError):
    await callback.answer("Неверный формат данных заказа.", show_alert=True)
    return

  order = await get_order(db, order_id)
  
  if not order:
    await callback.message.edit_text("Заказ не найден.")
    return
    
  text = f"<b>Заказ №{order['id']}</b>\n"
  
  for item in order["items"]:
    text += f"🟢 <b>{item['name']}</b> x <b>{item['quantity']}</b> шт., <b>{item["price"]}</b> $\n"

  text += f"\n💰 Общая стоимость: {order["total_price"]} $\n"
  text += f"Статус: {order['status']}"
  
  await callback.message.edit_text(
    text,
    reply_markup=kb.order(order_id)
  )


# История заказов
@router.message(F.text == '📚 История заказов')
async def show_orders(message: Message, db) -> None:
  tg_id = message.from_user.id
  user_id = await get_user_by_tg_id(db, tg_id)
  
  markup = await kb.history_orders(db, user_id)
  
  if not markup:
    await message.answer('🗑 Архив заказов пуст')
    return
  
  await message.answer('⭕ Ваши выполненные/отмененные заказы:', reply_markup=markup)

@router.callback_query(F.data == 'history_back')
async def show_orders(callback: CallbackQuery, db) -> None:
  tg_id = callback.from_user.id
  user_id = await get_user_by_tg_id(db, tg_id)
  
  markup = await kb.history_orders(db, user_id)
  
  if not markup:
    await callback.message.edit_text('🗑 Архив заказов пуст')
    return
  
  await callback.message.edit_text('⭕ Ваши выполненные/отмененные заказы:', reply_markup=markup)

  
@router.callback_query(F.data.startswith('history_order_'))
async def show_history_order(callback: CallbackQuery, db):
  try:
    order_id = int(callback.data.split('_')[-1])
  except (ValueError, IndexError):
    await callback.answer("Неверный формат данных заказа.", show_alert=True)
    return

  order = await get_order(db, order_id)
  
  if not order:
    await callback.message.edit_text("Заказ не найден.")
    return
    
  text = f"<b>Заказ №{order['id']}</b>\n"
  
  for item in order["items"]:
    text += f"🟢 <b>{item['name']}</b> x <b>{item['quantity']}</b> шт., <b>{item["price"]}</b> $\n"

  text += f"\n💰 Общая стоимость: {order["total_price"]} $\n"
  text += f"Статус: {order['status']}"
  
  await callback.message.edit_text(
    text,
    reply_markup=kb.history_order
  )
