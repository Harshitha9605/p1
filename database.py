# our_moments/database.py

import sqlite3
import os

if not os.path.exists('instance'):
    os.makedirs('instance')

conn = sqlite3.connect('instance/moments.db')
cursor = conn.cursor()

cursor.execute('''
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    shared_id TEXT NOT NULL,
    UNIQUE(username, shared_id)
);
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    note TEXT,
    image_url TEXT,
    shared_id TEXT NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id)
);
''')

conn.commit()
conn.close()

print("Database 'moments.db' created with 'users' and 'memories' tables.")