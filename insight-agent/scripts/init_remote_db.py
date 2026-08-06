from __future__ import annotations

import asyncio
from pathlib import Path

from app.infrastructure.config import ROOT_DIR, get_settings
from app.infrastructure.database import close_database, create_schema, engine


def statements(sql: str) -> list[str]:
    lines = [line for line in sql.splitlines() if not line.lstrip().startswith("--")]
    return [part.strip() for part in "\n".join(lines).split(";") if part.strip()]


async def main() -> None:
    settings = get_settings()
    print(f"Initializing: {settings.database_url.rsplit('@', 1)[-1]}")
    await create_schema()
    sql_path = Path(ROOT_DIR) / "examples" / "load_mysql.sql"
    async with engine.begin() as connection:
        for statement in statements(sql_path.read_text(encoding="utf-8")):
            await connection.exec_driver_sql(statement)
    await close_database()
    print("Core tables, demo tables, views and test data initialized successfully.")


if __name__ == "__main__":
    asyncio.run(main())
