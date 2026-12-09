import requests
import json

from database import data_handler

from dotenv import load_dotenv
import os

# Load environment variables from .env file
load_dotenv()  

def get_response():
    url = "https://api.atvertiedati.lv/v1/prices/fuel/latest?fuel_type=e95"
    headers = {
        'X-Api-Key': os.getenv('API_KEY')
    }


    response = requests.get(url, headers=headers) # type: ignore
    
    data = response.json()

    data_handler.save_data_to_db(data)



def get_response_from_file():
    with open('data.json', 'r') as file:
        data = json.load(file)

    data_handler.save_data_to_db(data)