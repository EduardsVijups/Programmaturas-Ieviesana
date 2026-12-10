import sqlite3
import pytest
from pathlib import Path
import tempfile
import os

# Import the module under test
from database import data_handler


class TestDataHandler:
    @pytest.fixture(autouse=True)
    def setup_teardown(self):
        # Create a temporary database file
        self.temp_db = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
        self.temp_db.close()

        # Patch the connection to use temp database
        self.original_conn = data_handler.conn
        self.original_cursor = data_handler.cursor

        data_handler.conn = sqlite3.connect(self.temp_db.name)
        data_handler.cursor = data_handler.conn.cursor()

        # Recreate table
        data_handler.cursor.execute('''
            CREATE TABLE IF NOT EXISTS fuel_prices (
                id INTEGER PRIMARY KEY,
                station TEXT,
                fuel_price REAL,
                price_date TEXT,
                fuel_type TEXT DEFAULT 'e95'
            )
        ''')
        data_handler.conn.commit()

        yield

        # Cleanup
        data_handler.conn.close()
        data_handler.conn = self.original_conn
        data_handler.cursor = self.original_cursor
        os.unlink(self.temp_db.name)

    def test_save_data_to_db_single_entry(self, sample_api_response):
        #Test saving a single day's fuel prices.
        data_handler.save_data_to_db(sample_api_response)

        # Verify data was inserted
        data_handler.cursor.execute('SELECT COUNT(*) FROM fuel_prices')
        count = data_handler.cursor.fetchone()[0]
        assert count == 4

        # Verify specific entry
        data_handler.cursor.execute(
            'SELECT station, fuel_price, price_date FROM fuel_prices WHERE station = ?',
            ('Circle K',)
        )
        row = data_handler.cursor.fetchone()
        assert row == ('Circle K', 1.594, '2026-12-09')

    def test_save_data_to_db_multiple_dates(self, sample_api_response_multiple_dates):
        #Test saving prices for multiple dates.
        data_handler.save_data_to_db(sample_api_response_multiple_dates)

        data_handler.cursor.execute('SELECT COUNT(*) FROM fuel_prices')
        count = data_handler.cursor.fetchone()[0]
        assert count == 6

        # Verify dates
        data_handler.cursor.execute('SELECT DISTINCT price_date FROM fuel_prices ORDER BY price_date')
        dates = [row[0] for row in data_handler.cursor.fetchall()]
        assert dates == ['2026-12-07', '2026-12-08', '2026-12-09']

    def test_save_data_to_db_idempotent(self, sample_api_response):
        #Test that saving same data twice creates duplicate entries (current behavior).
        data_handler.save_data_to_db(sample_api_response)
        data_handler.save_data_to_db(sample_api_response)

        data_handler.cursor.execute('SELECT COUNT(*) FROM fuel_prices')
        count = data_handler.cursor.fetchone()[0]
        assert count == 8  # 4 entries * 2 saves

    def test_get_data_from_db_at_date_exists(self, sample_api_response):
        #Test retrieving data for a date that exists.
        data_handler.save_data_to_db(sample_api_response)

        result = data_handler.get_data_from_db_at_date('2026-12-09')

        assert isinstance(result, dict)
        assert len(result) == 4
        # Check structure: {id: {station, price, price_date}}
        for key, value in result.items():
            assert 'station' in value
            assert 'price' in value
            assert 'price_date' in value
            assert value['price_date'] == '2026-12-09'

    def test_get_data_from_db_at_date_not_exists(self):
        #Test retrieving data for a date that doesn't exist.
        result = data_handler.get_data_from_db_at_date('2026-01-01')
        assert result == {}

    def test_get_data_from_db_at_date_empty_db(self):
        #Test retrieving from empty database.
        result = data_handler.get_data_from_db_at_date('2026-12-09')
        assert result == {}

    def test_get_price_history_empty(self):
        #Test price history with empty database.
        history = data_handler.get_price_history()
        assert history == {}

    def test_get_price_history_single_date(self, sample_api_response):
        #Test price history with single date.
        data_handler.save_data_to_db(sample_api_response)

        history = data_handler.get_price_history()

        assert len(history) == 4  # 4 stations
        for station, points in history.items():
            assert len(points) == 1
            assert points[0][0] == '2026-12-09'  # date
            assert isinstance(points[0][1], float)  # price

    def test_get_price_history_multiple_dates_ordered(self, sample_api_response_multiple_dates):
        #Test price history returns data ordered by date.
        data_handler.save_data_to_db(sample_api_response_multiple_dates)

        history = data_handler.get_price_history()

        # Check Circle K has 3 entries in date order
        circle_k_points = history['Circle K']
        assert len(circle_k_points) == 3
        dates = [p[0] for p in circle_k_points]
        assert dates == ['2026-12-07', '2026-12-08', '2026-12-09']

        # Check prices correspond to dates
        prices = [p[1] for p in circle_k_points]
        assert prices == [1.570, 1.580, 1.594]

    def test_get_price_history_all_stations(self, sample_api_response_multiple_dates):
        #Test price history includes all stations.
        data_handler.save_data_to_db(sample_api_response_multiple_dates)

        history = data_handler.get_price_history()

        assert 'Circle K' in history
        assert 'Viada' in history
        assert len(history) == 2


class TestDataHandlerEdgeCases:
    #Edge case tests for data_handler.

    @pytest.fixture(autouse=True)
    def setup_teardown(self):
        #Use a temporary database for each test.
        self.temp_db = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
        self.temp_db.close()

        self.original_conn = data_handler.conn
        self.original_cursor = data_handler.cursor

        data_handler.conn = sqlite3.connect(self.temp_db.name)
        data_handler.cursor = data_handler.conn.cursor()

        data_handler.cursor.execute('''
            CREATE TABLE IF NOT EXISTS fuel_prices (
                id INTEGER PRIMARY KEY,
                station TEXT,
                fuel_price REAL,
                price_date TEXT,
                fuel_type TEXT DEFAULT 'e95'
            )
        ''')
        data_handler.conn.commit()

        yield

        data_handler.conn.close()
        data_handler.conn = self.original_conn
        data_handler.cursor = self.original_cursor
        os.unlink(self.temp_db.name)

    def test_save_data_to_db_missing_keys_raises(self):
        #Test that malformed data raises KeyError.
        bad_data = {"data": {"fuel_types": {"e95": [{"station": "Test"}]}}}  # missing price, price_date

        with pytest.raises(KeyError):
            data_handler.save_data_to_db(bad_data)

    def test_save_data_to_db_empty_list(self):
        #Test saving empty price list.
        empty_data = {"data": {"fuel_types": {"e95": []}}}
        data_handler.save_data_to_db(empty_data)

        data_handler.cursor.execute('SELECT COUNT(*) FROM fuel_prices')
        count = data_handler.cursor.fetchone()[0]
        assert count == 0

    def test_special_characters_in_station_name(self):
        #Test station names with special characters.
        data = {
            "data": {
                "fuel_types": {
                    "e95": [
                        {"station": "Circle K & Co.", "price": 1.594, "price_date": "2026-12-09"},
                        {"station": "Viada (Latvia)", "price": 1.610, "price_date": "2026-12-09"},
                    ]
                }
            }
        }
        data_handler.save_data_to_db(data)

        result = data_handler.get_data_from_db_at_date('2026-12-09')
        stations = [v['station'] for v in result.values()]
        assert 'Circle K & Co.' in stations
        assert 'Viada (Latvia)' in stations