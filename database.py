
import os
import mysql.connector
from dotenv import load_dotenv

load_dotenv()


def get_db_connection():

    required_settings = ["DB_USER", "DB_PASSWORD", "DB_NAME"]

    for setting in required_settings:
        if not os.getenv(setting):
            raise RuntimeError(f"{setting} is missing from .env")

    connection = mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME")
    )

    return connection
