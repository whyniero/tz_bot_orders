from decimal import Decimal

async def get_user_by_tg_id(db, tg_id):
  async with db.acquire() as conn:
    async with conn.cursor() as cur:
      await cur.execute('SELECT * FROM users WHERE telegram_id = (%s);',
                       (tg_id,))
      r = await cur.fetchone()
      if not r: return
      return r[0]
 
async def add_user(db, username, tg_id):
  async with db.acquire() as conn:
    async with conn.cursor() as cur:
      await cur.execute(
        "INSERT INTO users (username, telegram_id) VALUES (%s, %s);",
        (username, tg_id)
      )
    await conn.commit()

# категории
async def get_categories(db):
  async with db.acquire() as conn:
    async with conn.cursor() as cur:
      await cur.execute(
        "SELECT * FROM categories",
      )
      rows = await cur.fetchall()
      if not rows: return []
      return [
        {'id': r[0],
         'name': r[1]
        }
      for r in rows]
        
async def get_products_by_cat(db, category_id: int) -> list:
  async with db.acquire() as conn:
    async with conn.cursor() as cur:
      await cur.execute(
        "SELECT * FROM products WHERE category_id = %s;",
        (category_id,)
      )
      rows = await cur.fetchall()
      if not rows: return []
      return [
        {'id': r[0],
         'name': r[1],
         "price": r[2],
         "category_id": r[3]
        }
      for r in rows]
        
async def get_product(db, product_id: int) -> dict | None:
  async with db.acquire() as conn:
    async with conn.cursor() as cur:
      await cur.execute('SELECT id, name, price, img, category_id FROM products WHERE id = %s;',
                       (product_id,))
      r = await cur.fetchone()
      if not r: return None
      return {
        "id": r[0],
        "name": r[1],
        "price": r[2],
        "img": r[3],
        "category_id": r[4]
      }
        
async def add_to_cart(db, user_id: int, product_id: int) -> None:
  async with db.acquire() as conn:
    async with conn.cursor() as cur:
      await cur.execute(
        """
        INSERT INTO cart (user_id, product_id, quantity)
        VALUES (%s, %s, 1)
        ON DUPLICATE KEY UPDATE quantity = quantity + 1;
        """,
        (user_id, product_id)
      )
    await conn.commit()
            
async def remove_from_cart(db, user_id: int, product_id: int) -> None:
  async with db.acquire() as conn:
    async with conn.cursor() as cur:
      await cur.execute(
        "DELETE FROM cart WHERE user_id = %s AND product_id = %s;",
        (user_id, product_id),
      )
    await conn.commit()
        
async def get_cart(db, user_id: int) -> list | None:
  async with db.acquire() as conn:
    async with conn.cursor() as cur:
      await cur.execute("""
        SELECT p.id, p.name, p.price, c.quantity
        FROM cart c
        JOIN products p ON c.product_id = p.id
        WHERE c.user_id = %s;
      """, (user_id,))
      rows = await cur.fetchall()
      if not rows: return None
      return [
        {"id": r[0],
         "name": r[1],
         "price": r[2],
         "quantity": r[3]
        }
      for r in rows]
            
async def get_cart_product(db, user_id: int, product_id: int) -> dict | None:
  async with db.acquire() as conn:
    async with conn.cursor() as cur:
      await cur.execute("""
        SELECT p.id, p.name, p.price, p.img, c.quantity
        FROM cart c
        JOIN products p ON c.product_id = p.id
        WHERE c.user_id = %s AND c.product_id = %s;
      """, (user_id, product_id))
      r = await cur.fetchone()
      if not r: return None
      return {
        "id": r[0],
        "name": r[1],
        "price": r[2],
        "img": r[3],
        "quantity": r[4]
      }
        
async def update_quantity(db, user_id: int, product_id: int, quantity: int) -> None:
  async with db.acquire() as conn:
    async with conn.cursor() as cur:
      await cur.execute(
        "UPDATE cart SET quantity = %s WHERE user_id = %s AND product_id = %s;",
        (quantity, user_id, product_id),
      )
    await conn.commit()
            
async def create_order(db, total_price: Decimal, user_id: int) -> dict:
  async with db.acquire() as conn:
    await conn.begin()
    try:
      async with conn.cursor() as cur:
        await cur.execute("INSERT INTO orders (price, status, user_id) VALUES (%s, %s, %s);",
                         (total_price, "pending", user_id))
        
        await cur.execute("SELECT LAST_INSERT_ID();")
        order_id = (await cur.fetchone())[0]

        cart_items = await get_cart(db, user_id)
        if not cart_items:
          raise ValueError("Корзина пуста")
        
        order_products_data = [
          (order_id, item["id"], item["quantity"]) for item in cart_items
        ]

        await cur.executemany(
          "INSERT INTO orders_products (order_id, product_id, quantity) VALUES (%s, %s, %s);",
          order_products_data
        )
        
        await cur.execute("DELETE FROM cart WHERE user_id = %s;", (user_id,))

        order_details = {
          "id": order_id,
          "status": "pending",
          "items": [
            {
              "name": item["name"],
              "price": item["price"],
              "quantity": item["quantity"]
            }
            for item in cart_items
          ]
        }
    
      await conn.commit()
      return order_details
    except Exception as e:
      await conn.rollback()
      raise e
    
async def get_orders(db, user_id: int) -> list | None:
  async with db.acquire() as conn:
    await conn.begin()
    try:
      async with conn.cursor() as cur:
        await cur.execute(
          """
          SELECT id, price, status, created_at FROM orders
          WHERE user_id = %s;
          """, (user_id,))
        rows = await cur.fetchall()
        if not rows:
          return None
        
        return [
          {
              "id": r[0],
              "price": r[1],
              "status": r[2],
              "created_at": r[3]
          }
          for r in rows
        ]
    finally:
      await conn.commit()
        
async def get_order(db, order_id: int) -> dict | None:
  async with db.acquire() as conn:
    await conn.begin()
    try:
      async with conn.cursor() as cur:
        await cur.execute("""
          SELECT
            o.id,
            o.status,
            o.price AS total_price,
            p.name,
            p.price,
            op.quantity
          FROM orders o
          JOIN orders_products op ON o.id = op.order_id
          JOIN products p ON op.product_id = p.id
          WHERE o.id = %s;
        """, (order_id,))
        rows = await cur.fetchall()
        
        if not rows:
          return None
        
        first_row = rows[0]
        order_id = first_row[0]
        status = first_row[1]
        total_price = first_row[2]
        
        order_items = [
          {
            "name": row[3],
            "price": row[4],
            "quantity": row[5]
          }
          for row in rows
        ]
        
        return {
          "id": order_id,
          "status": status,
          "items": order_items,
          "total_price": total_price
        }
        
    finally:
      await conn.commit()
    
async def get_history_orders(db, user_id: int) -> list | None:
  async with db.acquire() as conn:
    await conn.begin()
    try:
      async with conn.cursor() as cur:
        await cur.execute(
          """
          SELECT id, price, status, created_at FROM orders
          WHERE user_id = %s AND status IN (%s, %s);
          """, (user_id, "canceled", "delivered"))
        rows = await cur.fetchall()
        if not rows:
          return None
        
        return [
          {
              "id": r[0],
              "price": r[1],
              "status": r[2],
              "created_at": r[3]
          }
          for r in rows
        ]
    finally:
      await conn.commit()
        
        
async def cancel_order(db, order_id: int) -> list | None:
  async with db.acquire() as conn:
    await conn.begin()
    try:
      async with conn.cursor() as cur:
        await cur.execute(
          """
          UPDATE orders SET status = %s
          WHERE id = %s;
          """, ("canceled", order_id))
    finally:
      await conn.commit()
      
      
async def deliver_order(db, order_id: int) -> list | None:
  async with db.acquire() as conn:
    await conn.begin()
    try:
      async with conn.cursor() as cur:
        await cur.execute(
          """
          UPDATE orders SET status = "delivered"
          WHERE id = %s;
          """, (order_id,))
    finally:
      await conn.commit()
    

