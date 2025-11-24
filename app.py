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
app.register_blueprint(admin_queries_bp)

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
        # Перевіряємо, чи є car_id
        if "car_id" in d and d["car_id"]:
            try:
                # Пробуємо привести car_id до ObjectId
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
    receipts_list = []

    for receipt in db.receipts.find():

        ride = db.rides.find_one({"_id": receipt["ride_id"]})
        client_doc = db.clients.find_one({"_id": ride["client_id"]}) if ride else None
        driver_doc = db.drivers.find_one({"_id": ride["driver_id"]}) if ride else None

        receipts_list.append({
            "receipt_id": str(receipt["_id"]),
            "issued_at": receipt["issued_at"],
            "amount": receipt["amount"],
            "payment_method": receipt["payment_method"],
            "client_name": client_doc["full_name"] if client_doc else "Unknown",
            "driver_name": driver_doc["full_name"] if driver_doc else "Unknown",
            "from_address": ride["from_address"] if ride else "-",
            "to_address": ride["to_address"] if ride else "-"
        })

    return render_template("public/receipts.html", receipts=receipts_list)


@app.route("/admin")
@require_role("admin", "operator")
def admin_base():
    return render_template("admin/admin_base.html")


@app.route("/admin/users")
@require_role("admin")
def admin_users():
    users = list(db.keys.find())
    for u in users:
        u["_id"] = str(u["_id"])  # важливо для посилання на видалення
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
        message = "Користувача додано"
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
    flash("Користувача видалено")
    return redirect(url_for("admin/admin_users"))


@app.route("/admin/tables")
@require_role("admin", "operator")
def admin_tables():
    collections = db.list_collection_names()
    return render_template("admin/admin_tables.html", collections=collections)


@app.route("/admin/table/<name>", methods=["GET"])
@require_role("admin", "operator")
def admin_table_view(name):
    collection = db[name]

    q = request.args.get("q")
    rows = []

    if q:
        q_lower = q.lower()

        for row in collection.find():
            for key, value in row.items():

                # skip id
                if key == "_id":
                    continue

                # Перевести значення в строку без помилок
                value_str = str(value).lower()

                # Якщо знайдено — додаємо рядок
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
        # car_id залежить від taxi_service_id → JS підтягне
        select_options["car_id"] = []

    if name == "cars":
        select_options["taxi_service_id"] = list(db.taxi_services.find({}, {"name": 1}))

    if name == "dispatchers":
        select_options["taxi_service_id"] = list(db.taxi_services.find({}, {"name": 1}))

    if request.method == "POST":
        new_data = {}

        for key in fields:
            value = request.form.get(key)

            # ObjectId поля
            if key.endswith("_id") and value:
                value = ObjectId(value)

            # shifts — JSON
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

    # --- Підготовка select_options ---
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

            # ObjectId поля
            if key.endswith("_id") and value:
                value = ObjectId(value)

            # datetime поля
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
@require_role("admin", "operator")
def admin_queries():
    result = None
    error = None

    if request.method == "POST":
        pipeline_text = request.form["pipeline"]

        try:
            pipeline = json.loads(pipeline_text)  # БЕЗПЕЧНО
            result = list(db.rides.aggregate(pipeline))

            # перетворюємо ObjectId у str
            for r in result:
                for k, v in r.items():
                    if isinstance(v, ObjectId):
                        r[k] = str(v)

        except Exception as e:
            error = str(e)

    return render_template("admin/admin_queries.html", result=result, error=error)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        login_input = request.form["login"]
        password_input = request.form["password"]
        user = keys.find_one({"login": login_input})
        if user and check_password_hash(user["password"], password_input):
            # Зберігаємо словник user у сесії
            session["user"] = {
                "login": user["login"],
                "role": user["access_right"]
            }
            flash(f"Вітаємо, {user['login']}!")
            return redirect(url_for("index"))
        else:
            flash("Невірний логін або пароль")
            return redirect(url_for("login"))
    return render_template("auth/login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Ви вийшли з системи")
    return redirect(url_for("index"))


if __name__ == '__main__':
    app.run(debug=True)