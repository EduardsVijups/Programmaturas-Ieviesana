import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime
import tempfile
import os
import sqlite3

import daily_fetch
from database import data_handler


class TestDailyFetch:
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

        # Also patch the PROJECT_ROOT to use temp directory
        self.original_project_root = daily_fetch.PROJECT_ROOT
        daily_fetch.PROJECT_ROOT = Path(self.temp_db.name).parent

        yield

        data_handler.conn.close()
        data_handler.conn = self.original_conn
        data_handler.cursor = self.original_cursor
        daily_fetch.PROJECT_ROOT = self.original_project_root
        os.unlink(self.temp_db.name)

    @patch('daily_fetch.api_handler.get_response')
    def test_main_success(self, mock_api):
        #Test successful daily fetch.
        # Pre-populate with today's data so summary works
        today = datetime.now().strftime('%Y-%m-%d')
        data_handler.cursor.execute(
            'INSERT INTO fuel_prices (station, fuel_price, price_date, fuel_type) VALUES (?, ?, ?, ?)',
            ('Circle K', 1.594, today, 'e95')
        )
        data_handler.cursor.execute(
            'INSERT INTO fuel_prices (station, fuel_price, price_date, fuel_type) VALUES (?, ?, ?, ?)',
            ('Viada', 1.610, today, 'e95')
        )
        data_handler.conn.commit()

        result = daily_fetch.main()

        assert result == 0
        mock_api.assert_called_once()

    @patch('daily_fetch.api_handler.get_response')
    def test_main_api_failure(self, mock_api):
        #Test daily fetch handles API failure.
        mock_api.side_effect = Exception("API Error")

        result = daily_fetch.main()

        assert result == 1
        mock_api.assert_called_once()

    @patch('daily_fetch.api_handler.get_response')
    def test_main_logs_summary(self, mock_api, caplog):
        #Test that summary is logged.
        today = datetime.now().strftime('%Y-%m-%d')
        data_handler.cursor.execute(
            'INSERT INTO fuel_prices (station, fuel_price, price_date, fuel_type) VALUES (?, ?, ?, ?)',
            ('Circle K', 1.594, today, 'e95')
        )
        data_handler.cursor.execute(
            'INSERT INTO fuel_prices (station, fuel_price, price_date, fuel_type) VALUES (?, ?, ?, ?)',
            ('Viada', 1.610, today, 'e95')
        )
        data_handler.conn.commit()

        with caplog.at_level('INFO'):
            result = daily_fetch.main()

        assert result == 0
        # Check log messages
        log_messages = [record.message for record in caplog.records]
        assert any('Daily fuel price fetch started' in msg for msg in log_messages)
        assert any('Successfully fetched and saved' in msg for msg in log_messages)
        assert any('Cheapest:' in msg for msg in log_messages)
        assert any('Average price:' in msg for msg in log_messages)
        assert any('Total stations:' in msg for msg in log_messages)
        assert any('Daily fetch completed successfully' in msg for msg in log_messages)

    @patch('daily_fetch.api_handler.get_response')
    def test_main_empty_database(self, mock_api, caplog):
        #Test daily fetch with empty database (no summary data).
        with caplog.at_level('INFO'):
            result = daily_fetch.main()

        assert result == 0
        log_messages = [record.message for record in caplog.records]
        # Should not have summary logs since no data
        assert not any('Cheapest:' in msg for msg in log_messages)
        assert not any('Average price:' in msg for msg in log_messages)


# Need to import Path
from pathlib import Path