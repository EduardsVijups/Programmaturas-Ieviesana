import sqlite3

conn = sqlite3.connect('database/fuel_prices.db')

cursor = conn.cursor()

cursor.execute('''
    CREATE TABLE IF NOT EXISTS fuel_prices (
        id INTEGER PRIMARY KEY,
        station TEXT,
        fuel_price REAL,
        price_date TEXT,
        fuel_type TEXT DEFAULT 'e95'
    )
''')

conn.commit()

def save_data_to_db(data):
    for item in data['data']['fuel_types']['e95']:
        cursor.execute('''
            INSERT INTO fuel_prices (station, fuel_price, price_date, fuel_type)
            VALUES (?, ?, ?, ?)
        ''', (item['station'], item['price'], item['price_date'], 'e95'))

    conn.commit()

def get_data_from_db_at_date(date):
    cursor.execute('SELECT * FROM fuel_prices WHERE price_date = ?', (date,))
    rows = cursor.fetchall()

    t = {}
    for row in rows:
        t[row[0]] = {'station': row[1], 'price': row[2], 'price_date': row[3], 'fuel_type': row[4]}
    return t

def get_price_history():
    """Return {station: [(price_date, price), ...]} ordered by date."""
    cursor.execute('SELECT station, price_date, fuel_price FROM fuel_prices ORDER BY price_date')
    history = {}
    for station, price_date, price in cursor.fetchall():
        history.setdefault(station, []).append((price_date, price))
    return history
