import sqlite3

DATABASE_NAME = "projectflow.db"


def get_connection(db_path=DATABASE_NAME):
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    return connection


def create_table(db_path=DATABASE_NAME):
    connection = get_connection(db_path)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            status TEXT DEFAULT 'Pending',
            priority TEXT DEFAULT 'Medium',
            due_date TEXT
        )
    """)

    connection.commit()
    connection.close()


def add_task(title, description="", priority="Medium",
             due_date=None, db_path=DATABASE_NAME):

    connection = get_connection(db_path)

    cursor = connection.execute("""
        INSERT INTO tasks
        (title, description, priority, due_date)
        VALUES (?, ?, ?, ?)
    """, (title, description, priority, due_date))

    task_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return task_id


def get_all_tasks(db_path=DATABASE_NAME):
    connection = get_connection(db_path)

    tasks = connection.execute(
        "SELECT * FROM tasks ORDER BY id DESC"
    ).fetchall()

    connection.close()

    return [dict(task) for task in tasks]


def update_task_status(task_id, status, db_path=DATABASE_NAME):
    connection = get_connection(db_path)

    cursor = connection.execute("""
        UPDATE tasks
        SET status = ?
        WHERE id = ?
    """, (status, task_id))

    connection.commit()
    updated = cursor.rowcount > 0
    connection.close()

    return updated


def delete_task(task_id, db_path=DATABASE_NAME):
    connection = get_connection(db_path)

    cursor = connection.execute(
        "DELETE FROM tasks WHERE id = ?",
        (task_id,)
    )

    connection.commit()
    deleted = cursor.rowcount > 0
    connection.close()

    return deleted
