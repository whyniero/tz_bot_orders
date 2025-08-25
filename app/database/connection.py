from os import getenv
from dotenv import load_dotenv
import aiomysql

load_dotenv()

async def create_pool():
  pool = await aiomysql.create_pool(
    host=getenv("DB_HOST"),
    port=int(getenv("DB_PORT")),
    user=getenv("DB_USER"),
    password=getenv("DB_PASSWORD"),
    db=getenv("DB_NAME"),
    autocommit=False,
  )
  return pool