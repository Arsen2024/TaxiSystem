from flask import Blueprint, render_template, request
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



@admin_queries_bp.route("/admin/queries/page", methods=["GET", "POST"])
def admin_queries_page():
    result = None
    error = None
    query_name = None

    if request.method == "POST":
        action = request.form.get("action")
        query_name = action

        try:
            if action == "q1":
                name = request.form.get("service_name")
                service = taxi_services.find_one({"name": name})
                if not service:
                    raise Exception("Службу не знайдено!")

                result = list(
                    rides.find({"service_id": service["_id"]},
                               {"from_address": 1, "to_address": 1, "_id": 0})
                )

            elif action == "q2":
                year = int(request.form.get("year", 2015))
                result = list(cars.find({"year": {"$lt": year}, "tech_inspection_valid": False}))

            elif action == "q3":
                brand = request.form.get("brand")
                result = list(drivers.aggregate([
                    {"$lookup": {
                        "from": "cars",
                        "localField": "car_id",
                        "foreignField": "_id",
                        "as": "car"
                    }},
                    {"$unwind": "$car"},
                    {"$match": {"car.brand": brand}},
                    {"$project": {"full_name": 1, "phone": 1, "car_plate": "$car.plate"}}
                ]))

            elif action == "q4":
                today = datetime.now().date()
                start = datetime(today.year, today.month, today.day)
                end = start + timedelta(days=1)

                result = list(drivers.aggregate([
                    {"$lookup": {
                        "from": "rides",
                        "localField": "_id",
                        "foreignField": "driver_id",
                        "as": "rides"
                    }},
                    {"$match": {"rides": {
                        "$not": {"$elemMatch": {
                            "start_time": {"$gte": start, "$lt": end}
                        }}
                    }}},
                    {"$project": {"full_name": 1, "phone": 1}}
                ]))

            elif action == "q5":
                address = request.form.get("address")
                result = list(rides.aggregate([
                    {"$match": {"from_address": address}},
                    {"$lookup": {
                        "from": "clients",
                        "localField": "client_id",
                        "foreignField": "_id",
                        "as": "client"
                    }},
                    {"$unwind": "$client"},
                    {"$project": {"full_name": "$client.full_name", "phone": "$client.phone"}}
                ]))

            elif action == "q6":
                result = list(rides.aggregate([
                    {"$group": {"_id": "$dispatcher_id", "count": {"$sum": 1}}},
                    {"$lookup": {
                        "from": "dispatchers",
                        "localField": "_id",
                        "foreignField": "_id",
                        "as": "dispatch"
                    }},
                    {"$unwind": "$dispatch"},
                    {"$project": {"full_name": "$dispatch.full_name", "count": 1}}
                ]))

            elif action == "q7":
                days = int(request.form.get("days"))
                start_date = datetime.now() - timedelta(days=days)

                result = list(rides.aggregate([
                    {"$match": {"start_time": {"$gte": start_date}}},
                    {"$group": {"_id": "$service_id", "cnt": {"$sum": 1}}},
                    {"$sort": {"cnt": -1}},
                    {"$limit": 1}
                ]))

            elif action == "q8":
                plate = request.form.get("plate")
                car = cars.find_one({"plate": plate})
                if not car:
                    raise Exception("Авто не знайдено!")

                today = datetime.now().date()
                start = datetime(today.year, today.month, today.day)
                end = start + timedelta(days=1)

                result = list(rides.aggregate([
                    {"$match": {"car_id": car["_id"], "start_time": {"$gte": start, "$lt": end}}},
                    {"$group": {"_id": None, "total_km": {"$sum": "$distance_km"}}}
                ]))

            elif action == "q9":
                result = list(rides.aggregate([
                    {"$group": {"_id": "$client_id", "services": {"$addToSet": "$service_id"}}},
                    {"$match": {"services.1": {"$exists": True}}},
                    {"$lookup": {
                        "from": "clients",
                        "localField": "_id",
                        "foreignField": "_id",
                        "as": "client"
                    }},
                    {"$unwind": "$client"}
                ]))


            elif action == "q10":
                full_name = request.form.get("client_name")
                client_obj = clients.find_one({"full_name": full_name})

                if not client_obj:
                    raise Exception("Клієнта не знайдено!")

                week_ago = datetime.now() - timedelta(days=7)
                month_ago = datetime.now() - timedelta(days=30)

                result = {

                    "поїздки_за_тиждень": list(rides.find(

                        {"client_id": client_obj["_id"], "start_time": {"$gte": week_ago}},

                        {"from_address": 1, "to_address": 1, "_id": 0}

                    )),

                    "кількість_викликів_за_місяць": list(rides.aggregate([

                        {"$match": {"client_id": client_obj["_id"], "call_time": {"$gte": month_ago}}},

                        {"$group": {"_id": "$client_id", "count": {"$sum": 1}}}

                    ]))

                }

            else:
                raise Exception("Невідомий запит!")

            result = convert_object_ids(result)

        except Exception as e:
            error = str(e)


    return render_template("admin/admin_queries_page.html", result=result, error=error, selected=query_name)

