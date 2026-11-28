from psycopg_pool import ConnectionPool


def create_pool(dsn: str) -> ConnectionPool:
    return ConnectionPool(
        conninfo=dsn,
        min_size=1,
        max_size=5,
        open=False,
        timeout=15.0,
        max_idle=300.0,
        check=ConnectionPool.check_connection,
        kwargs={"prepare_threshold": None},
    )
