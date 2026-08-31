from flask import Blueprint, render_template

ussd_bp = Blueprint("ussd", __name__)


@ussd_bp.route("/ussd")
def ussd():
    return render_template("ussd.html")
