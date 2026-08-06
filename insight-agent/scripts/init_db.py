import asyncio

from app.infrastructure.database import create_schema

if __name__ == "__main__":
    asyncio.run(create_schema())
