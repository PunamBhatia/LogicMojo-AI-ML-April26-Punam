import sqlite3

def init_db():
    conn = sqlite3.connect("enterprise_sales.db")
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS customers (
        customer_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        region TEXT NOT NULL,
        tier TEXT NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        order_id INTEGER PRIMARY KEY,
        customer_id INTEGER,
        product TEXT NOT NULL,
        amount REAL NOT NULL,
        order_date TEXT NOT NULL,
        FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
    )
    """)

    cursor.executemany("INSERT OR IGNORE INTO customers VALUES (?, ?, ?, ?)", [
        (1, "Acme Corp", "North", "Enterprise"),
        (2, "Globex Inc", "West", "Mid-Market"),
        (3, "Soylent Ltd", "East", "Enterprise"),
        (4, "Initech", "South", "SMB")
    ])

    cursor.executemany("INSERT OR IGNORE INTO orders VALUES (?, ?, ?, ?, ?)", [
        (101, 1, "Cloud Analytics Suite", 15000.00, "2026-10-15"),
        (102, 1, "API Gateway Add-on", 4500.00, "2026-11-02"),
        (103, 2, "Data Warehouse Sync", 8200.00, "2026-11-18"),
        (104, 3, "Cloud Analytics Suite", 15000.00, "2026-12-01"),
        (105, 4, "Starter Seat Pack", 1200.00, "2026-12-10")
    ])

    conn.commit()
    conn.close()
    print("Database 'enterprise_sales.db' initialized successfully.")


if __name__ == "__main__":
    init_db()