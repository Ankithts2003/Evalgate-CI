from __future__ import annotations

from collections.abc import Iterator

from evalgate_core.config import Settings, get_settings
from evalgate_core.storage.db import DatabaseConnection, connect, init_schema


def get_db() -> Iterator[DatabaseConnection]:
    settings: Settings = get_settings()
    connection = connect(settings.database_url)
    init_schema(connection)
    try:
        yield connection
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
