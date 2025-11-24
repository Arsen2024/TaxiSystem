from pymongo import MongoClient

client = MongoClient("mongodb://127.0.0.1:27017/")

db = client["taxi_system"]

taxi_services = db["taxi_services"]
drivers = db["drivers"]
dispatchers = db["dispatchers"]
cars = db["cars"]
clients = db["clients"]
rides = db["rides"]
receipts = db["receipts"]
keys = db["keys"]