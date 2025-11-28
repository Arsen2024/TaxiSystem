from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import check_password_hash
from db import *
from datetime import datetime, timedelta
from bson.objectid import ObjectId

auth_bp=Blueprint("auth_bp", __name__, url_prefix="")

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        login_input = request.form["login"]
        password_input = request.form["password"]

        if not login_input or not password_input:
            flash("Заповніть всі поля!", "error")
            return redirect(url_for("auth_bp.login"))

        user = keys.find_one({"login": login_input})

        if user and check_password_hash(user["password"], password_input):

            if user.get("access_right") == "guest" and user.get("request_pending", False):
                flash("Ваша заявка на авторизацію ще не підтверджена адміністратором!", "info")
                return redirect(url_for("auth_bp.login"))

            session["user"] = {
                "login": user["login"],
                "role": user["access_right"]
            }
            flash(f"Вітаємо, {user['login']}!", "success")
            return redirect(url_for("index"))

        flash("Невірний логін або пароль. Якщо ви новий користувач — подайте заявку на доступ.", "info")
        return redirect(url_for("guest_request", login_input=login_input))

    return render_template("auth/login.html")
