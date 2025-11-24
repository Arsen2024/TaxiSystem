from flask import Blueprint, render_template
from db import *
from datetime import datetime, timedelta
from bson.objectid import ObjectId

admin_queries_bp = Blueprint("admin_queries_bp", __name__)

def convert_object_ids(value):
    if isinstance(value, ObjectId):
        return str(value)

    if isinstance(value, list):
        return [convert_object_ids(v) for v in value]

    if isinstance(value, dict):
        return {k: convert_object_ids(v) for k, v in value.items()}

    return value



@admin_queries_bp.route("/admin/queries/page")
def admin_queries_page():
    result = {}

    # 1) Всі адреси по службі
    service_id = taxi_services.find_one({"name": "Taxi Kyiv"})["_id"]
    result['1_адреси_по_службі'] = list(
        rides.find({"service_id": service_id}, {"from_address": 1, "to_address": 1, "_id": 0})
    )

    result['2_авто_старі_і_без_ТО'] = list(
        cars.find(
            {"year": {"$lt": 2015}, "tech_inspection_valid": False}
        )
    )

    brand = "Toyota"

    result["3_водії_по_марці"] = list(
        drivers.aggregate([
            {
                "$lookup": {
                    "from": "cars",
                    "localField": "car_id",
                    "foreignField": "_id",
                    "as": "car"
                }
            },
            {"$unwind": "$car"},
            {"$match": {"car.brand": brand}},
            {
                "$project": {
                    "_id": 0,
                    "full_name": 1,
                    "phone": 1,
                    "car_plate": "$car.plate",
                    "car_brand": "$car.brand"
                }
            }
        ])
    )

    today = datetime.now().date()
    start = datetime(today.year, today.month, today.day)
    end = start + timedelta(days=1)

    result["4_водії_без_замовлень"] = list(
        drivers.aggregate([
            {
                "$lookup": {
                    "from": "rides",
                    "localField": "_id",
                    "foreignField": "driver_id",
                    "as": "rides"
                }
            },
            {"$match": {
                "rides": {
                    "$not": {"$elemMatch": {"start_time": {"$gte": start, "$lt": end}}}
                }
            }},
            {"$project": {"full_name": 1, "phone": 1}}
        ])
    )

    address = "Kyiv, Hrushevskoho 12"

    result["5_клієнти_по_адресі"] = list(
        rides.aggregate([
            {"$match": {"from_address": address}},
            {
                "$lookup": {
                    "from": "clients",
                    "localField": "client_id",
                    "foreignField": "_id",
                    "as": "client"
                }
            },
            {"$unwind": "$client"},
            {"$project": {"client.full_name": 1, "client.phone": 1, "_id": 0}}
        ])
    )

    result["6_диспетчери_за_день"] = list(
        rides.aggregate([
            {"$match": {"call_time": {"$gte": start, "$lt": end}}},
            {"$group": {"_id": "$dispatcher_id", "count": {"$sum": 1}}},
            {
                "$lookup": {
                    "from": "dispatchers",
                    "localField": "_id",
                    "foreignField": "_id",
                    "as": "dispatcher"
                }
            },
            {"$unwind": "$dispatcher"},
            {"$project": {"count": 1, "dispatcher.full_name": 1}}
        ])
    )

    service_id = taxi_services.find_one({"name": "Taxi Kyiv"})["_id"]

    result["6_водії_по_службі_кожного_дня"] = list(
        rides.aggregate([
            {"$match": {"service_id": service_id}},
            {
                "$group": {
                    "_id": {"driver_id": "$driver_id", "day": {"$dayOfMonth": "$start_time"}},
                    "count": {"$sum": 1}
                }
            }
        ])
    )

    start_period = datetime.now() - timedelta(days=10)

    result["7_топ_служба"] = list(
        rides.aggregate([
            {"$match": {"start_time": {"$gte": start_period}}},
            {"$group": {"_id": "$service_id", "cnt": {"$sum": 1}}},
            {"$sort": {"cnt": -1}},
            {"$limit": 1}
        ])
    )

    result["7_служби_більше_100"] = list(
        rides.aggregate([
            {
                "$match": {
                    "start_time": {"$type": "date"}  # ← важливо!
                }
            },
            {
                "$group": {
                    "_id": {
                        "service_id": "$service_id",
                        "day": {"$dayOfMonth": "$start_time"}
                    },
                    "cnt": {"$sum": 1}
                }
            },
            {
                "$match": {
                    "cnt": {"$gt": 100}
                }
            }
        ])
    )

    plate = "AA1111BB"
    car = cars.find_one({"plate": plate})

    result["8_пробіг_за_день"] = list(
        rides.aggregate([
            {"$match": {
                "car_id": car["_id"],
                "start_time": {"$gte": start, "$lt": end}
            }},
            {"$group": {"_id": "$car_id", "total_km": {"$sum": "$distance_km"}}}
        ])
    )

    result["9_клієнти_декілька_служб"] = list(
        rides.aggregate([
            {"$group": {"_id": "$client_id", "services": {"$addToSet": "$service_id"}}},
            {"$match": {"services.1": {"$exists": True}}},
            {
                "$lookup": {
                    "from": "clients",
                    "localField": "_id",
                    "foreignField": "_id",
                    "as": "client"
                }
            },
            {"$unwind": "$client"}
        ])
    )

    client_obj = clients.find_one({"full_name": "Клієнт Один"})

    week_ago = datetime.now() - timedelta(days=7)

    result["10_поїздки_за_тиждень"] = list(
        rides.find(
            {
                "client_id": client_obj["_id"],
                "start_time": {"$gte": week_ago}
            },
            {"to_address": 1, "from_address": 1, "_id": 0}
        )
    )

    month_ago = datetime.now() - timedelta(days=30)

    result["10_викликів_за_місяць"] = list(
        rides.aggregate([
            # Беремо всі виклики за останній місяць з call_time
            {"$match": {"call_time": {"$gte": month_ago}}},
            # Групуємо по клієнту
            {"$group": {"_id": "$client_id", "count": {"$sum": 1}}},
            # Додаємо дані про клієнта
            {
                "$lookup": {
                    "from": "clients",
                    "localField": "_id",
                    "foreignField": "_id",
                    "as": "client"
                }
            },
            {"$unwind": "$client"},
            # Виводимо клієнта та кількість викликів
            {"$project": {
                "client_id": "$_id",
                "count": 1,
                "full_name": "$client.full_name"
            }},
            # Опційно сортуємо за кількістю викликів
            {"$sort": {"count": -1}}
        ])
    )

    result = convert_object_ids(result)

    return render_template("admin/admin_queries_page.html", result=result)

