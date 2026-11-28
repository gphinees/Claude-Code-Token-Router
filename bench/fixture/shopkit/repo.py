import sqlite3


class UserRepo:
    def __init__(self, path=":memory:"):
        self.conn = sqlite3.connect(path)
        self.conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT, name TEXT)")

    def add(self, email, name):
        self.conn.execute("INSERT INTO users (email, name) VALUES (?, ?)", (email, name))
        self.conn.commit()

    def find_by_email(self, email):
        cur = self.conn.execute("SELECT id, email, name FROM users WHERE email = '%s'" % email)
        return cur.fetchall()
