from flask import Flask, jsonify, request, render_template, redirect, url_for, session, flash, json
from db import *
from werkzeug.security import check_password_hash, generate_password_hash
from bson.objectid import ObjectId
from bson import errors as bson_errors
from functools import wraps
from datetime import datetime

app = Flask(__name__)
app.secret_key = "super secret key"

from admin_queries import admin_queries_bp
from blueprints.auth import auth_bp

app.register_blueprint(admin_queries_bp)
app.register_blueprint(auth_bp)


def require_role(*roles):
    def wrapper(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if "user" not in session:
                return redirect(url_for("login"))
            if session["user"]["role"] not in roles:
                return "Access denied", 403
            return f(*args, **kwargs)
        return decorated
    return wrapper


@app.route("/")
def index():
    services = list(db.taxi_services.find())
    return render_template('public/index.html', services=services)


@app.route("/drivers")
def drivers_page():
    all_drivers = list(db.drivers.find())

    for d in all_drivers:
        if "car_id" in d and d["car_id"]:
            try:
                car = db.cars.find_one({"_id": ObjectId(d["car_id"])})
                d["car_plate"] = car["plate"] if car else "Немає авто"
            except bson_errors.InvalidId:
                d["car_plate"] = "Немає авто"
        else:
            d["car_plate"] = "Немає авто"

    return render_template("public/drivers.html", drivers=all_drivers)


@app.route("/cars")
def cars_page():
        cars_list = list(db.cars.find())
        return render_template("public/cars.html", cars=cars_list)


@app.route("/clients")
def clients_page():
    clients_list = list(db.clients.find())
    return render_template("public/clients.html", clients=clients_list)


@app.route("/api/taxi_services")
def api_taxi_services():
    services = list(db.taxi_services.find({}, {"name": 1, "phone": 1, "owner": 1}))
    for s in services:
        s["_id"] = str(s["_id"])
    return jsonify(services)


@app.route("/rides")
def rides_page():
    rides_list = []
    for ride in db.rides.find():
        client_doc = db.clients.find_one({"_id": ride["client_id"]})
        driver_doc = db.drivers.find_one({"_id": ride["driver_id"]})
        service_doc = db.taxi_services.find_one({"_id": ride["service_id"]})

        rides_list.append({
            "from_address": ride["from_address"],
            "to_address": ride["to_address"],
            "client_name": client_doc["full_name"] if client_doc else "Unknown",
            "driver_name": driver_doc["full_name"] if driver_doc else "Unknown",
            "service_name": service_doc["name"] if service_doc else "Unknown",
            "distance_km": ride.get("distance_km", 0),
            "time": ride.get("time", 0),
            "price": ride["price"],
            "status": ride["status"]
        })

    return render_template("public/rides.html", rides=rides_list)


@app.route("/receipts")
def receipts_page():
    completed_rides = list(db.rides.find({"status": "completed"}))

    for ride in completed_rides:
        existing_receipt = db.receipts.find_one({"ride_id": ride["_id"]})

        if not existing_receipt:
            new_receipt = {
                "ride_id": ride["_id"],
                "issued_at": datetime.now(),
                "amount": ride.get("price", 0),
                "payment_method": ride.get("payment_method", "cash")
            }
            db.receipts.insert_one(new_receipt)

    receipts_list = []

    for receipt in db.receipts.find():

        ride = db.rides.find_one({"_id": receipt["ride_id"]})
        if not ride:
            continue

        client_doc = db.clients.find_one({"_id": ride["client_id"]})
        driver_doc = db.drivers.find_one({"_id": ride["driver_id"]})

        receipts_list.append({
            "receipt_id": str(receipt["_id"]),
            "issued_at": receipt["issued_at"],
            "amount": receipt["amount"],
            "payment_method": receipt["payment_method"],
            "client_name": client_doc["full_name"] if client_doc else "Unknown",
            "driver_name": driver_doc["full_name"] if driver_doc else "Unknown",
            "from_address": ride.get("from_address", "-"),
            "to_address": ride.get("to_address", "-")
        })

    return render_template("public/receipts.html", receipts=receipts_list)


@app.route("/admin")
@require_role("admin", "operator", "authorized")
def admin_base():
    return render_template("admin/admin_base.html")


@app.route("/admin/users")
@require_role("admin")
def admin_users():
    users = list(db.keys.find())
    for u in users:
        u["_id"] = str(u["_id"])
    return render_template("admin/admin_users.html", users=users)


@app.route("/admin/users/new", methods=["GET", "POST"])
@require_role("admin")
def add_user():
    message = ""
    if request.method == "POST":
        login_input = request.form["login"]
        password_input = request.form["password"]
        access_right = request.form["access_right"]
        keys.insert_one({
            "login": login_input,
            "password": generate_password_hash(password_input),
            "access_right": access_right
        })
        flash("Користувача додано", "success")
    return render_template("admin/add_user.html", message=message)


@app.route("/admin/users/delete_page")
@require_role("admin")
def delete_users_page():
    users = list(db.keys.find())
    for u in users:
        u["_id"] = str(u["_id"])
    return render_template("admin/delete_user.html", users=users)


@app.route("/admin/users/delete/<user_id>", methods=["POST", "GET"])
@require_role("admin")
def delete_user(user_id):
    db.keys.delete_one({"_id": ObjectId(user_id)})
    flash("Користувача видалено", "success")
    return redirect(url_for("admin_users"))


@app.route("/admin/tables")
@require_role("admin", "operator", "authorized")
def admin_tables():
    collections = db.list_collection_names()
    return render_template("admin/admin_tables.html", collections=collections)


@app.route("/admin/table/<name>", methods=["GET"])
@require_role("admin", "operator", "authorized")
def admin_table_view(name):
    collection = db[name]

    q = request.args.get("q")
    rows = []

    if q:
        q_lower = q.lower()

        for row in collection.find():
            for key, value in row.items():

                if key == "_id":
                    continue

                value_str = str(value).lower()

                if q_lower in value_str:
                    row["_id"] = str(row["_id"])
                    rows.append(row)
                    break
    else:
        rows = list(collection.find())
        for r in rows:
            r["_id"] = str(r["_id"])

    return render_template("admin/table_view.html", name=name, rows=rows, search=q)


@app.route("/admin/table/<name>/new", methods=["GET", "POST"])
@require_role("admin", "operator")
def admin_add_record(name):
    collection = db[name]

    sample = collection.find_one()
    fields = []
    if sample:
        fields = [key for key in sample.keys() if key != "_id"]

    select_options = {}

    if name == "rides":
        select_options["client_id"] = list(db.clients.find({}, {"full_name": 1}))
        select_options["service_id"] = list(db.taxi_services.find({}, {"name": 1}))
        select_options["driver_id"] = []
        select_options["dispatcher_id"] = []

    if name == "drivers":
        select_options["taxi_service_id"] = list(db.taxi_services.find({}, {"name": 1}))
        select_options["car_id"] = []

    if name == "cars":
        select_options["taxi_service_id"] = list(db.taxi_services.find({}, {"name": 1}))

    if name == "dispatchers":
        select_options["taxi_service_id"] = list(db.taxi_services.find({}, {"name": 1}))

    if request.method == "POST":
        new_data = {}

        for key in fields:
            value = request.form.get(key)

            if key.endswith("_id") and value:
                value = ObjectId(value)

            if key == "shifts" and value:
                value = json.loads(value)

            if ("time" in key) and value:
                try:
                    value = datetime.strptime(value, "%Y-%m-%dT%H:%M")
                except ValueError:
                    pass

            new_data[key] = value

        collection.insert_one(new_data)
        return redirect(url_for("admin_table_view", name=name))

    return render_template("admin/add_record.html", name=name, fields=fields, select_options=select_options)


@app.route("/api/drivers/by_service/<service_id>")
def api_drivers_by_service(service_id):
    drivers_list = list(db.drivers.find(
        {"taxi_service_id": ObjectId(service_id)},
        {"full_name": 1}
    ))
    for d in drivers_list:
        d["_id"] = str(d["_id"])
    return jsonify(drivers_list)


@app.route("/api/dispatchers/by_service/<service_id>")
def api_dispatchers_by_service(service_id):
    dispatchers_list = list(db.dispatchers.find(
        {"taxi_service_id": ObjectId(service_id)},
        {"full_name": 1}
    ))
    for d in dispatchers_list:
        d["_id"] = str(d["_id"])
    return jsonify(dispatchers_list)


@app.route("/api/cars/by_service/<service_id>")
def api_cars_by_service(service_id):
    cars_list = list(db.cars.find(
        {"taxi_service_id": ObjectId(service_id)},
        {"plate": 1}
    ))
    for c in cars_list:
        c["_id"] = str(c["_id"])
    return jsonify(cars_list)


@app.template_filter('datetimeformat')
def datetimeformat(value):
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%dT%H:%M")
    return value


@app.route("/admin/table/<name>/edit/<record_id>", methods=["GET", "POST"])
@require_role("admin", "operator")
def admin_edit_record(name, record_id):
    collection = db[name]
    record = collection.find_one({"_id": ObjectId(record_id)})

    if not record:
        return "Record not found", 404

    record["_id"] = str(record["_id"])
    for key in record:
        if isinstance(record[key], ObjectId):
            record[key] = str(record[key])

    select_options = {}
    if name == "rides":
        select_options["client_id"] = list(db.clients.find({}, {"full_name": 1}))
        select_options["driver_id"] = list(db.drivers.find({}, {"full_name": 1}))
        select_options["dispatcher_id"] = list(db.dispatchers.find({}, {"full_name": 1}))
        select_options["service_id"] = list(db.taxi_services.find({}, {"name": 1}))

    if name == "drivers":
        select_options["taxi_service_id"] = list(db.taxi_services.find({}, {"name": 1}))
        select_options["car_id"] = []
        record["shifts"] = record.get("shifts", [])

    if name == "cars":
        select_options["taxi_service_id"] = list(db.taxi_services.find({}, {"name": 1}))

    if name == "dispatchers":
        select_options["taxi_service_id"] = list(db.taxi_services.find({}, {"name": 1}))

    if request.method == "POST":
        new_data = {}

        for key in record.keys():
            if key == "_id":
                continue
            value = request.form.get(key)

            if key.endswith("_id") and value:
                value = ObjectId(value)

            if "time" in key and value:
                try:
                    value = datetime.strptime(value, "%Y-%m-%dT%H:%M")
                except ValueError:
                    pass

            new_data[key] = value

        collection.update_one({"_id": ObjectId(record_id)}, {"$set": new_data})
        return redirect(url_for("admin_table_view", name=name))

    return render_template("admin/edit_record.html", name=name, record=record, select_options=select_options)


@app.route("/admin/table/<name>/delete/<record_id>", methods=["POST"])
@require_role("admin", "operator")
def admin_delete_record(name, record_id):
    db[name].delete_one({"_id": ObjectId(record_id)})
    return redirect(url_for("admin_table_view", name=name))


@app.route("/admin/queries", methods=["GET", "POST"])
@require_role("admin", "operator", "authorized")
def admin_queries():
    error = None

    if request.method == "POST":
        action = request.form.get("action")

        if action == "run":
            pipeline_text = request.form["pipeline"]
            try:
                pipeline = json.loads(pipeline_text)
                result = list(db.rides.aggregate(pipeline))

                for r in result:
                    for k, v in r.items():
                        if isinstance(v, ObjectId):
                            r[k] = str(v)

                session["last_pipeline"] = pipeline_text
                session["last_result"] = result
            except Exception as e:
                error = str(e)

        elif action == "save":
            if "last_pipeline" in session and "last_result" in session:
                db.saved_queries.insert_one({
                    "user": session["user"]["login"],
                    "pipeline": session["last_pipeline"],
                    "result": session["last_result"],
                    "timestamp": datetime.now()
                })
                flash("Результат збережено!", "success")
            else:
                flash("Немає результату для збереження!", "info")

    saved = list(db.saved_queries.find().sort("timestamp", -1))
    for item in saved:
        item["_id"] = str(item["_id"])
        item["timestamp"] = str(item["timestamp"])

    return render_template("admin/admin_queries.html", result=session.get("last_result"), saved=saved, error=error)


@app.route("/admin/queries/delete/<query_id>", methods=["POST"])
@require_role("admin", "operator", "authorized")
def delete_saved_query(query_id):
    try:
        db.saved_queries.delete_one({"_id": ObjectId(query_id)})
        flash("Запис успішно видалено!", "success")
    except Exception as e:
        flash(f"Помилка при видаленні: {e}", "error")

    return redirect(url_for("admin_queries"))


@app.route("/admin/guest_requests")
@require_role("admin")
def admin_guest_requests():
    pending_users = list(keys.find({"access_right": "guest", "request_pending": True}))
    for u in pending_users:
        u["_id"] = str(u["_id"])
    return render_template("admin/guest_requests.html", requests=pending_users)


@app.route("/admin/guest_requests/approve/<user_id>", methods=["POST"])
@require_role("admin")
def approve_guest(user_id):
    keys.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"access_right": "authorized", "request_pending": False}}
    )
    flash("Користувача підвищено до Авторизованого!", "success")
    return redirect(url_for("admin_guest_requests"))


@app.route("/admin/guest_requests/reject/<user_id>", methods=["POST"])
@require_role("admin")
def reject_guest(user_id):
    keys.delete_one({"_id": ObjectId(user_id)})
    flash("Заявку відхилено.", "info")
    return redirect(url_for("admin_guest_requests"))



@app.route("/guest_request", methods=["GET", "POST"])
def guest_request():
    login_input = request.args.get("login_input", "")

    if request.method == "POST":
        login_input = request.form["login"]
        password_input = request.form.get("password", "").strip()

        if not login_input:
            flash("Логін обов'язковий для створення заявки.", "error")
            return redirect(url_for("guest_request", login_input=login_input))

        if not password_input:
            flash("Пароль обов'язковий для створення заявки.", "error")
            return redirect(url_for("guest_request", login_input=login_input))

        if keys.find_one({"login": login_input}):
            flash("Такий користувач уже існує, виконайте вхід.", "info")
            return redirect(url_for("auth_bp.login"))

        keys.insert_one({
            "login": login_input,
            "password": generate_password_hash(password_input),
            "access_right": "guest",
            "request_pending": True
        })

        flash("Заявку відправлено! Зачекайте підтвердження адміністратора.", "success")
        return redirect(url_for("auth_bp.login"))

    return render_template("auth/guest_request.html", login_input=login_input)


@app.route("/logout")
def logout():
    session.clear()
    flash("Ви вийшли з системи", "success")
    return redirect(url_for("index"))


if __name__ == '__main__':
    app.run(debug=True)