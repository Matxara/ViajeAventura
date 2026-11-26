import os
import sqlite3
from pathlib import Path

import pymysql
from dotenv import load_dotenv

load_dotenv()

DEFAULT_ENGINE = "sqlite"
DEFAULT_DB_PATH = "viajes_aventura.db"
SUPPORTED_ENGINES = ("sqlite", "mysql")
DATABASE_ERRORS = (sqlite3.Error, pymysql.MySQLError)
INTEGRITY_ERRORS = (sqlite3.IntegrityError, pymysql.IntegrityError)


def get_engine():
    engine = os.getenv("DB_ENGINE", DEFAULT_ENGINE).strip().lower()
    if engine not in SUPPORTED_ENGINES:
        raise ValueError("DB_ENGINE debe ser 'sqlite' o 'mysql'.")
    return engine


def get_placeholder():
    return "?" if get_engine() == "sqlite" else "%s"


def get_db_path():
    return Path(os.getenv("DB_PATH", DEFAULT_DB_PATH))


def describe_database():
    if get_engine() == "sqlite":
        return f"SQLite ({get_db_path()})"
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "3306")
    return f"MySQL ({host}:{port}/{os.getenv('DB_NAME', '')})"


def _connect_sqlite():
    connection = sqlite3.connect(get_db_path())
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _connect_mysql():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME"),
        charset="utf8mb4",
        connect_timeout=5,
    )


def get_connection():
    if get_engine() == "sqlite":
        return _connect_sqlite()
    return _connect_mysql()


def check_connection():
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT 1")
        return cursor.fetchone()[0] == 1
    finally:
        connection.close()
