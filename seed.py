from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
from bson.objectid import ObjectId
from db import taxi_services, drivers, dispatchers, cars, clients, rides, receipts, keys

def clear_collections():
    taxi_services.delete_many({})
    drivers.delete_many({})
    dispatchers.delete_many({})
    cars.delete_many({})
    clients.delete_many({})
    rides.delete_many({})
    receipts.delete_many({})
    keys.delete_many({})

def seed():
    clear_collections()
    # 1) taxi services
    s1 = taxi_services.insert_one({
        "name": "Taxi Kyiv",
        "phone": "+380441234567",
        "owner": "Іван Петров",
        "legal_address": "Kyiv, Khreshchatyk 1",
        "license_number": "TX-123456"
    }).inserted_id

    s2 = taxi_services.insert_one({
        "name": "CityTaxi",
        "phone": "+380501112233",
        "owner": "Олег Мороз",
        "legal_address": "Kyiv, Shevchenka 10",
        "license_number": "CT-7654321"
    }).inserted_id

    # 2) cars
    car1 = cars.insert_one({
        "plate": "AA1111BB",
        "brand": "Toyota",
        "model": "Prius",
        "year": 2012,
        "tech_inspection_valid": False,
        "taxi_service_id": s1,
        "status": "waiting"
    }).inserted_id

    car2 = cars.insert_one({
        "plate": "CE2222CC",
        "brand": "Skoda",
        "model": "Octavia",
        "year": 2018,
        "tech_inspection_valid": True,
        "taxi_service_id": s1,
        "status": "on_ride"
    }).inserted_id

    car3 = cars.insert_one({
        "plate": "BK3333DD",
        "brand": "Toyota",
        "model": "Camry",
        "year": 2014,
        "tech_inspection_valid": False,
        "taxi_service_id": s2,
        "status": "inactive"
    }).inserted_id

    # 3) drivers
    d1 = drivers.insert_one({
        "full_name": "Іван Іванов",
        "phone": "+380671112233",
        "role": "driver",
        "license_number": "B123456",
        "taxi_service_id": s1,
        "car_id": car1,
        "shifts": [
            {"weekday": 0, "start": "08:00", "end": "20:00"},
            {"weekday": 2, "start": "08:00", "end": "20:00"}
        ]
    }).inserted_id

    d2 = drivers.insert_one({
        "full_name": "Петро Петров",
        "phone": "+380671122334",
        "role": "driver",
        "license_number": "B234567",
        "taxi_service_id": s1,
        "car_id": car2,
        "shifts": [
            {"weekday": 1, "start": "08:00", "end": "20:00"},
            {"weekday": 3, "start": "08:00", "end": "20:00"}
        ]
    }).inserted_id

    d3 = drivers.insert_one({
        "full_name": "Олександр Коваль",
        "phone": "+380671133445",
        "role": "driver",
        "license_number": "B345678",
        "taxi_service_id": s2,
        "car_id": car3,
        "shifts": [
            {"weekday": 4, "start": "10:00", "end": "22:00"}
        ]
    }).inserted_id

    # 4) dispatchers
    disp1 = dispatchers.insert_one({
        "full_name": "Марія Диспетчер",
        "phone": "+380504445566",
        "role": "dispatcher",
        "taxi_service_id": s1
    }).inserted_id

    # 5) clients
    c1 = clients.insert_one({
        "client_number": "C1001",
        "full_name": "Клієнт Один",
        "address": "Kyiv, Shevchenka 5",
        "phone": "+380639998877"
    }).inserted_id

    c2 = clients.insert_one({
        "client_number": "C1002",
        "full_name": "Клієнт Два",
        "address": "Kyiv, Hrushevskoho 12",
        "phone": "+380639997766"
    }).inserted_id

    # 6) rides (calls)
    now = datetime.now()
    rides.insert_many([
        {
            "client_id": c1,
            "driver_id": d1,
            "service_id": s1,
            "dispatcher_id": disp1,
            "from_address": "Kyiv, Shevchenka 5",
            "to_address": "Kyiv, Khreshchatyk 1",
            "call_time": now - timedelta(days=1, hours=12),
            "scheduled_time": None,
            "start_time": now - timedelta(days=1, hours=11, minutes=52),
            "end_time": now - timedelta(days=1, hours=11, minutes=37),
            "distance_km": 5.2,
            "status": "completed",
            "price": 120.0
        },
        {
            "client_id": c2,
            "driver_id": d2,
            "service_id": s1,
            "dispatcher_id": disp1,
            "from_address": "Kyiv, Hrushevskoho 12",
            "to_address": "Kyiv, Shevchenka 5",
            "call_time": now - timedelta(hours=3),
            "scheduled_time": None,
            "start_time": now - timedelta(hours=2, minutes=50),
            "end_time": now - timedelta(hours=2, minutes=35),
            "distance_km": 3.5,
            "status": "completed",
            "price": 90.0
        },
        {
            "client_id": c1,
            "driver_id": d3,
            "service_id": s2,
            "dispatcher_id": None,
            "from_address": "Kyiv, Shevchenka 5",
            "to_address": "Kyiv, Airport",
            "call_time": now - timedelta(days=5),
            "scheduled_time": now + timedelta(days=4),
            "start_time": None,
            "end_time": None,
            "distance_km": None,
            "status": "scheduled",
            "price": None
        }
    ])

    # 7) receipts
    # for each completed ride create a simple receipt
    for r in rides.find({"status": "completed"}):
        receipts.insert_one({
            "ride_id": r["_id"],
            "issued_at": r["end_time"],
            "amount": r["price"],
            "payment_method": "cash"
        })

    # 8) keys (users & access rights) - паролі хешовані
    keys.insert_many([
        {
            "login": "admin",
            "password": generate_password_hash("adminpass"),
            "access_right": "admin"
        },
        {
            "login": "operator",
            "password": generate_password_hash("operatorpass"),
            "access_right": "operator"
        },
        {
            "login": "authorized",
            "password": generate_password_hash("authpass"),
            "access_right": "authorized"
        },
        {
            "login": "guest",
            "password": generate_password_hash("guestpass"),
            "access_right": "guest"
        }
    ])

    print("Seeding complete.")

if __name__ == '__main__':
    seed()