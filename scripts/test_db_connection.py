
import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from .env")

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 15}
)

try:
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT version();")
        )
        print("DATABASE CONNECTION: SUCCESS")
        print("PostgreSQL version:")
        print(result.scalar())

except Exception as error:
    print("DATABASE CONNECTION: FAILED")
    print(type(error).__name__)
    print(str(error)[:500])

finally:
    engine.dispose()
