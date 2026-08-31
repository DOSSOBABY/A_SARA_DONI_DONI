from flask import Blueprint, render_template, redirect, url_for, jsonify, request, flash, current_app
from flask_login import login_required, current_user

from models import db, Produit, ProduitImage, Objectif
from services.upload_images import valider_et_sauvegarder_images, ImageInvalide
from services.audit import log_action
from services.support import vue_support_acteur

vendeur_bp = Blueprint("vendeur", __name__, url_prefix="/vendeur")


def _require_vendeur():
    from models import Vendeur
    return isinstance(current_user._get_current_object(), Vendeur)


@vendeur_bp.route("/dashboard")
@login_required
def dashboard():
    if not _require_vendeur():
        return redirect(url_for("auth.connexion"))
    produits = Produit.query.filter_by(vendeur_id=current_user.id).all()
    produit_ids = [p.id for p in produits]
    objectifs = Objectif.query.filter(Objectif.produit_id.in_(produit_ids)).all() if produit_ids else []
    ventes_payees = [o for o in objectifs if o.statut == "paye"]

    collecte_par_produit = []
    for p in produits:
        objectifs_produit = [o for o in objectifs if o.produit_id == p.id]
        collecte = sum(o.montant_actuel for o in objectifs_produit)
        collecte_par_produit.append({"nom": p.nom, "collecte": collecte, "prix": p.prix})

    return render_template(
        "vendeur/dashboard.html", produits=produits, objectifs=objectifs, ventes_payees=ventes_payees,
        collecte_par_produit=collecte_par_produit,
    )


@vendeur_bp.route("/produit/nouveau", methods=["GET", "POST"])
@login_required
def produit_nouveau():
    if not _require_vendeur():
        return redirect(url_for("auth.connexion"))

    cfg = current_app.config

    if request.method == "POST":
        nom = request.form.get("nom", "").strip()
        prix = request.form.get("prix", type=int)
        description = request.form.get("description", "").strip()
        fichiers = request.files.getlist("images")

        if not nom or not prix or prix <= 0:
            flash("Nom et prix (positif) sont obligatoires.", "danger")
            return redirect(url_for("vendeur.produit_nouveau"))

        produit = Produit(nom=nom, prix=prix, description=description, vendeur_id=current_user.id)
        db.session.add(produit)
        db.session.flush()  # obtenir produit.id avant de nommer les fichiers

        try:
            chemins = valider_et_sauvegarder_images(fichiers, cfg, produit.id)
        except ImageInvalide as e:
            db.session.rollback()
            flash(str(e), "danger")
            return redirect(url_for("vendeur.produit_nouveau"))

        for i, chemin in enumerate(chemins):
            db.session.add(ProduitImage(produit_id=produit.id, chemin=chemin, ordre=i))

        db.session.commit()
        log_action(current_user.telephone, "creation_produit", f"produit:{produit.id}")
        flash(f"Produit « {nom} » ajouté avec {len(chemins)} image(s).", "success")
        return redirect(url_for("vendeur.dashboard"))

    return render_template(
        "vendeur/produit_nouveau.html",
        taille_min_ko=cfg["TAILLE_IMAGE_MIN_OCTETS"] // 1024,
        taille_max_mo=cfg["TAILLE_IMAGE_MAX_OCTETS"] // (1024 * 1024),
        nb_images_max=cfg["NB_IMAGES_MAX_PAR_PRODUIT"],
        extensions=sorted(cfg["EXTENSIONS_AUTORISEES"]),
    )


@vendeur_bp.route("/api/vendeur/dashboard")
@login_required
def api_dashboard():
    if not _require_vendeur():
        return jsonify({"erreur": "accès refusé"}), 403
    produits = Produit.query.filter_by(vendeur_id=current_user.id).all()
    produit_ids = [p.id for p in produits]
    objectifs = Objectif.query.filter(Objectif.produit_id.in_(produit_ids)).all() if produit_ids else []
    return jsonify({
        "produits": [{"id": p.id, "nom": p.nom, "prix": p.prix} for p in produits],
        "reservations_actives": len([o for o in objectifs if o.statut == "actif"]),
        "ventes_payees": len([o for o in objectifs if o.statut == "paye"]),
    })


@vendeur_bp.route("/support", methods=["GET", "POST"])
@login_required
def support():
    if not _require_vendeur():
        return redirect(url_for("auth.connexion"))
    return vue_support_acteur("vendeur", current_user.id, titre="Support — Espace Vendeur", identifiant_audit=current_user.telephone)
