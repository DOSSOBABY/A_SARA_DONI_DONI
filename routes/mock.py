from flask import Blueprint, jsonify, request

from services.paiements import get_solde_mock, simuler_debit

mock_bp = Blueprint("mock", __name__, url_prefix="/mock")


@mock_bp.route("/solde")
def solde():
    telephone = request.args.get("telephone")
    return jsonify({"telephone": telephone, "solde": get_solde_mock(telephone), "devise": "FCFA"})


@mock_bp.route("/debit", methods=["POST"])
def debit():
    data = request.get_json(silent=True) or {}
    telephone = data.get("telephone")
    montant = data.get("montant", 0)
    succes, message = simuler_debit(telephone, montant)
    return jsonify({"succes": succes, "message": message, "montant": montant})
