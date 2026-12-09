"""Pytest configuration and shared fixtures."""
import sys
from pathlib import Path
import pytest

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture
def sample_api_response():
    #Sample API response matching atvertiedati.lv structure.
    return {
        "data": {
            "fuel_types": {
                "e95": [
                    {"station": "Circle K", "price": 1.594, "price_date": "2026-12-09"},
                    {"station": "Viada", "price": 1.610, "price_date": "2026-12-09"},
                    {"station": "Neste", "price": 1.650, "price_date": "2026-12-09"},
                    {"station": "Lukoil", "price": 1.670, "price_date": "2026-12-09"},
                ]
            }
        }
    }


@pytest.fixture
def sample_api_response_multiple_dates():
    #Sample API response with multiple dates.
    return {
        "data": {
            "fuel_types": {
                "e95": [
                    {"station": "Circle K", "price": 1.594, "price_date": "2026-12-09"},
                    {"station": "Viada", "price": 1.610, "price_date": "2026-12-09"},
                    {"station": "Circle K", "price": 1.580, "price_date": "2026-12-08"},
                    {"station": "Viada", "price": 1.595, "price_date": "2026-12-08"},
                    {"station": "Circle K", "price": 1.570, "price_date": "2026-12-07"},
                    {"station": "Viada", "price": 1.585, "price_date": "2026-12-07"},
                ]
            }
        }
    }