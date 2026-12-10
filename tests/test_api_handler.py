"""Tests for api_handler.py"""
import json
import pytest
from unittest.mock import patch, mock_open, MagicMock
import tempfile
import os

import api_handler
from database import data_handler


class TestApiHandler:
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

    @patch('api_handler.requests.get')
    @patch('api_handler.os.getenv')
    def test_get_response_success(self, mock_getenv, mock_get, sample_api_response):
        #Test successful API response handling.
        mock_getenv.return_value = 'test-api-key'
        mock_response = MagicMock()
        mock_response.json.return_value = sample_api_response
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        api_handler.get_response()

        # Verify API was called correctly
        mock_get.assert_called_once()
        args, kwargs = mock_get.call_args
        assert args[0] == "https://api.atvertiedati.lv/v1/prices/fuel/latest?fuel_type=e95"
        assert kwargs['headers']['X-Api-Key'] == 'test-api-key'

        # Verify data was saved to DB
        result = data_handler.get_data_from_db_at_date('2026-12-09')
        assert len(result) == 4

    @patch('api_handler.requests.get')
    @patch('api_handler.os.getenv')
    def test_get_response_http_error(self, mock_getenv, mock_get):
        #Test handling of HTTP errors
        mock_getenv.return_value = 'test-api-key'
        mock_response = MagicMock()
        mock_response.json.return_value = {"error": "Unauthorized"}
        mock_response.raise_for_status.side_effect = Exception("401 Unauthorized")
        mock_get.return_value = mock_response

        try:
            api_handler.get_response()
        except Exception:
            pass 

        # Verify API was called
        mock_get.assert_called_once()

    @patch('api_handler.requests.get')
    @patch('api_handler.os.getenv')
    def test_get_response_connection_error(self, mock_getenv, mock_get):
        #Test handling of connection errors.
        mock_getenv.return_value = 'test-api-key'
        mock_get.side_effect = Exception("Connection refused")

        with pytest.raises(Exception, match="Connection refused"):
            api_handler.get_response()

    @patch('api_handler.os.getenv')
    def test_get_response_missing_api_key(self, mock_getenv):
        #Test handling of missing API key.
        mock_getenv.return_value = None

        with pytest.raises(Exception):
            api_handler.get_response()

    def test_get_response_from_file_success(self, sample_api_response):
        #Test loading data from JSON file.
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(sample_api_response, f)
            temp_file = f.name

        try:
            # Patch the filename used in the function
            with patch('api_handler.open', mock_open(read_data=json.dumps(sample_api_response))):
                api_handler.get_response_from_file()

            # Verify data was saved to DB
            result = data_handler.get_data_from_db_at_date('2026-12-09')
            assert len(result) == 4
        finally:
            os.unlink(temp_file)

    def test_get_response_from_file_not_found(self):
        #Test handling of missing JSON file.
        with patch('api_handler.open', side_effect=FileNotFoundError):
            with pytest.raises(FileNotFoundError):
                api_handler.get_response_from_file()

    def test_get_response_from_file_invalid_json(self):
        #Test handling of invalid JSON.
        with patch('api_handler.open', mock_open(read_data='invalid json')):
            with pytest.raises(json.JSONDecodeError):
                api_handler.get_response_from_file()


# Need to import sqlite3 for the fixture
import sqlite3