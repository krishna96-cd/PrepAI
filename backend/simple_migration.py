import sqlite3

conn = sqlite3.connect("interview_prep.db")
cursor = conn.cursor()
cursor.execute("PRAGMA table_info(chat_sessions)")
columns = [row[1] for row in cursor.fetchall()]
if "assistant_id" not in columns:
    cursor.execute("ALTER TABLE chat_sessions ADD COLUMN assistant_id INTEGER")
    conn.commit()
    print("Added assistant_id column")
else:
    print("assistant_id column already exists")
conn.close()
