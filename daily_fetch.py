import sys
import logging
from datetime import datetime
from pathlib import Path


import api_handler
from database import data_handler


# Configure logging
PROJECT_ROOT = Path(__file__).parent
LOG_DIR = PROJECT_ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "daily_fetch.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


def main():
    logger.info("=" * 50)
    logger.info("Daily fuel price fetch started")
    logger.info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    try:
        api_handler.get_response()
        logger.info("Successfully fetched and saved fuel prices via api_handler")

        # Log summary from database
        today = datetime.now().strftime("%Y-%m-%d")
        data = data_handler.get_data_from_db_at_date(today)
        if data:
            prices = [v["price"] for v in data.values()]
            cheapest = min(data.values(), key=lambda v: v["price"])
            avg_price = sum(prices) / len(prices)
            logger.info(f"Cheapest: {cheapest['station']} at {cheapest['price']:.3f} EUR/l")
            logger.info(f"Average price: {avg_price:.3f} EUR/l")
            logger.info(f"Total stations: {len(data)}")

        logger.info("Daily fetch completed successfully")
        return 0

    except Exception as e:
        logger.exception(f"Daily fetch failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())