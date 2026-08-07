import sqlite3
import subprocess

API_KEY = "demo-secret-key-do-not-use"


def unsafe_login(username: str):
    connection = sqlite3.connect(":memory:")
    return connection.execute(f"SELECT * FROM users WHERE username='{username}'").fetchall()


def unsafe_calculate(expression: str):
    return eval(expression)


def unsafe_command(value: str):
    return subprocess.run("echo " + value, shell=True, capture_output=True)
