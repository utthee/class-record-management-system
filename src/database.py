from psycopg2 import pool
from psycopg2.extras import RealDictCursor, RealDictRow

from config import HOST, USER, PASSWORD, DATABASE

from contextlib import contextmanager
from enum import Enum
from threading import Lock

class FetchMode(Enum):
    NONE = 'none'
    ONE = 'one'
    ALL = 'all'

_connection_pool : pool.ThreadedConnectionPool = None
_pool_lock = Lock()

def start_pool():
    global _connection_pool
    with _pool_lock:
        if _connection_pool is not None:
            return

        # PostgreSQL only allows 100 connections by default.
        _connection_pool = pool.ThreadedConnectionPool(
            minconn=1,
            maxconn=20,
            host=HOST,
            user=USER,
            password=PASSWORD,
            database=DATABASE
        )

def get_connection():
    global _connection_pool
    if _connection_pool is None:
        start_pool()
    return _connection_pool.getconn()

def release_connection(conn):
    global _connection_pool
    if _connection_pool:
        _connection_pool.putconn(conn)

def close_pool():
    global _connection_pool
    if _connection_pool:
        _connection_pool.closeall()
        _connection_pool = None

@contextmanager
def db_cursor(as_dict : bool = False):
    """
    Open a cursor for one transaction. It commits when the block finishes. If
    anything fails, it rolls back every change in the block and raises the error.
    """
    db = get_connection()
    try:
        with db.cursor(cursor_factory=RealDictCursor if as_dict else None) as cursor:
            yield cursor
        db.commit()
    except Exception:
        # The connection may already be lost, and a failed rollback
        # must not hide the original error.
        if not db.closed:
            db.rollback()
        raise
    finally:
        release_connection(db)

def execute_query(
        query : str,
        params : tuple | None = None,
        fetch : FetchMode = FetchMode.NONE,
        as_dict : bool = False
    ) -> list[tuple] | list[RealDictRow] | None:
    """
    Helper function for executing database queries. \n
    The parameters are as follows:
    - query (required) : str - the query that will be executed
    - params (default: None): tuple | None  - the parameters that will be formatted into the query
    - fetch (default: FetchMode.NONE): FetchMode - how the results will be fetched
    - as_dict (default: False): bool - returns fetch results as a list of dictionaries instead of tuples
    
    The function will either return a list of tuples or dictionaries, or none, depending on the
    provided arguments.
    """
    with db_cursor(as_dict) as cursor:
        cursor.execute(query, params or ())

        if fetch == FetchMode.ONE:
            return cursor.fetchone()
        if fetch == FetchMode.ALL:
            return cursor.fetchall()
        return None
