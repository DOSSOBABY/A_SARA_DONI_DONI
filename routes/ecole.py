from flask import Blueprint, render_template, redirect, url_for, jsonify, request
from flask_login import login_required, current_user

from models import Classe, Objectif, Utilisateur
from services.support import vue_support_acteur

ecole_bp = Blueprint("ecole", __name__, url_prefix="/ecole")


def _require_ecole():
    from models import Ecole
    return isinstance(current_user._get_current_object(), Ecole)


@ecole_bp.route("/dashboard")
@login_required
def dashboard():
    if not _require_ecole():
        return redirect(url_for("auth.connexion"))
    classes = Classe.query.filter_by(ecole_id=current_user.id).all()
    classe_ids = [c.id for c in classes]
    objectifs = Objectif.query.filter(Objectif.classe_id.in_(classe_ids)).all() if classe_ids else []
    paiements_recus = sum(o.montant_total for o in objectifs if o.statut == "paye")

    collecte_par_classe = []
    for c in classes:
        objectifs_classe = [o for o in objectifs if o.classe_id == c.id]
        collecte = sum(o.montant_actuel for o in objectifs_classe)
        collecte_par_classe.append({"nom": c.nom, "collecte": collecte, "objectif": c.frais_annuels})

    return render_template(
        "ecole/dashboard.html", classes=classes, objectifs=objectifs, paiements_recus=paiements_recus,
        collecte_par_classe=collecte_par_classe,
    )


@ecole_bp.route("/api/ecole/dashboard")
@login_required
def api_dashboard():
    if not _require_ecole():
        return jsonify({"erreur": "accès refusé"}), 403
    classes = Classe.query.filter_by(ecole_id=current_user.id).all()
    classe_ids = [c.id for c in classes]
    objectifs = Objectif.query.filter(Objectif.classe_id.in_(classe_ids)).all() if classe_ids else []
    return jsonify({
        "classes": [{"id": c.id, "nom": c.nom, "frais_annuels": c.frais_annuels} for c in classes],
        "eleves_suivis": len(objectifs),
        "paiements_recus": sum(o.montant_total for o in objectifs if o.statut == "paye"),
    })


@ecole_bp.route("/support", methods=["GET", "POST"])
@login_required
def support():
    if not _require_ecole():
        return redirect(url_for("auth.connexion"))
    return vue_support_acteur("ecole", current_user.id, titre="Support — Espace École", identifiant_audit=current_user.code)
