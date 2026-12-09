from datetime import datetime
from database import data_handler
import pages.gui as gui
import api_handler as api


def main():
    dateString = datetime.today().strftime('%Y-%m-%d')
    data_from_db = data_handler.get_data_from_db_at_date(dateString)

    if not data_from_db:
        api.get_response()
        main()
    else:
        gui.initialize_gui()

main()