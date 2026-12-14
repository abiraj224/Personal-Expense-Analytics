
import os
import mysql.connector
from abc import ABC, abstractmethod


# Abstraction
class Database(ABC):

    @abstractmethod
    def get_connection(self):
        pass


# Inheritance
class MySQLDatabase(Database):

    def __init__(self):

        # Encapsulation
        self.__config = {
            "host": os.getenv("DB_HOST", "localhost"),
            "user": os.getenv("DB_USER", "root"),
            "password": os.getenv("DB_PASSWORD", "Abiraj22@"),
            "database": os.getenv("DB_NAME", "expense_analytics")
        }

    def get_connection(self):
        return mysql.connector.connect(**self.__config)

    def execute_query(self, query, values=None, fetch=None):

        connection = self.get_connection()
        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute(query, values or ())

            if fetch == "one":
                return cursor.fetchone()

            if fetch == "all":
                return cursor.fetchall()

            connection.commit()

            if query.strip().upper().startswith("INSERT"):
                return cursor.lastrowid

            return cursor.rowcount

        except Exception:
            connection.rollback()
            raise

        finally:
            cursor.close()
            connection.close()


# Object
db = MySQLDatabase()
