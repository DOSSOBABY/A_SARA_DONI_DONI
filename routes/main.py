from flask import Blueprint, render_template
from flask_login import current_user

from models import Utilisateur, Ecole, Vendeur, Objectif, Transaction

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def accueil():
    stats = {
        "epargnants": Utilisateur.query.count(),
        "ecoles_partenaires": Ecole.query.count(),
        "vendeurs_partenaires": Vendeur.query.count(),
        "volume_epargne": sum(o.montant_actuel for o in Objectif.query.all()),
        "objectifs_atteints": Objectif.query.filter(Objectif.statut.in_(["atteint", "paye"])).count(),
        "transactions_reussies": Transaction.query.filter_by(statut="succes").count(),
    }
    return render_template("accueil.html", stats=stats)


@main_bp.route("/vision")
def vision():
    return render_template("vision.html")
