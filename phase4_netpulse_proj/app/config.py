import os

from dotenv import load_dotenv
from sqlalchemy.engine import URL

load_dotenv()

MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "netpulse")
MYSQL_USER = os.getenv("MYSQL_USER", "netpulse")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
DEVICE_REPOSITORY = os.getenv("DEVICE_REPOSITORY", "memory").lower()

DATABASE_URL = os.getenv("DATABASE_URL") or URL.create(
    drivername="mysql+pymysql",
    username=MYSQL_USER,
    password=MYSQL_PASSWORD,
    host=MYSQL_HOST,
    port=MYSQL_PORT,
    database=MYSQL_DATABASE,
).render_as_string(hide_password=False)
