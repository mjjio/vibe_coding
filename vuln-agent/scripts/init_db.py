import asyncio

from vulnagent.infrastructure.database import close_database, create_schema


async def main() -> None:
    await create_schema()
    await close_database()
    print("VulnAgent database schema initialized.")


if __name__ == "__main__":
    asyncio.run(main())
