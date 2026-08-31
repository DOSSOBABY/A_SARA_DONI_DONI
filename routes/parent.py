from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user

from models import db, Utilisateur, Ecole, Classe, Vendeur, Produit, Prestataire, Objectif, Transaction, Rechargement
from services.calcul_epargne import montant_quotidien, montant_dernier_prelevement, frais_abandon
from services.paiements import simuler_debit, simuler_confirmation_rechargement, OPERATEURS
from services.notifications import notifier
from services.audit import log_action
from services.support import vue_support_acteur

parent_bp = Blueprint("parent", __name__, url_prefix="/parent")


def _require_utilisateur():
    return isinstance(current_user._get_current_object(), Utilisateur)


@parent_bp.route("/dashboard")
@login_required
def dashboard():
    if not _require_utilisateur():
        return redirect(url_for("auth.connexion"))
    objectifs = Objectif.query.filter_by(utilisateur_id=current_user.id).order_by(
        Objectif.date_debut.desc()
    ).all()
    solde_total = sum(o.montant_actuel for o in objectifs)
    prochains = [o for o in objectifs if o.statut == "actif"][:5]
    return render_template(
        "parent/dashboard.html", objectifs=objectifs, solde_total=solde_total, prochains=prochains
    )


# ---------- ECOLI WARI (§3.2) ----------

@parent_bp.route("/ecoli-wari/nouveau", methods=["GET", "POST"])
@login_required
def ecoli_wari_nouveau():
    if request.method == "POST":
        ecole_id = request.form.get("ecole_id", type=int)
        classe_id = request.form.get("classe_id", type=int)
        date_echeance = request.form.get("date_echeance")

        classe = Classe.query.get(classe_id)
        if not classe:
            flash("Classe introuvable.", "danger")
            return redirect(url_for("parent.ecoli_wari_nouveau"))

        echeance = datetime.strptime(date_echeance, "%Y-%m-%d").date()
        obj = Objectif(
            utilisateur_id=current_user.id,
            type="ecoli_wari",
            montant_total=classe.frais_annuels,
            montant_actuel=0,
            date_echeance=echeance,
            statut="actif",
            ecole_id=ecole_id,
            classe_id=classe_id,
        )
        db.session.add(obj)
        db.session.commit()
        log_action(current_user.telephone, "creation_objectif", f"objectif:{obj.id} (ecoli_wari)")
        notifier(current_user.id, f"Objectif ECOLI WARI créé pour {classe.nom} — {classe.frais_annuels} FCFA")
        flash("Objectif d'épargne scolaire créé.", "success")
        return redirect(url_for("parent.objectif_detail", objectif_id=obj.id))

    ecoles = Ecole.query.all()
    return render_template("parent/ecoli_wari_nouveau.html", ecoles=ecoles)


@parent_bp.route("/api/classes/<int:ecole_id>")
@login_required
def api_classes_par_ecole(ecole_id):
    classes = Classe.query.filter_by(ecole_id=ecole_id).all()
    return jsonify([{"id": c.id, "nom": c.nom, "frais_annuels": c.frais_annuels} for c in classes])


# ---------- A Sara Doni Doni — achats et factures (§3.3) ----------

@parent_bp.route("/achat/nouveau", methods=["GET", "POST"])
@login_required
def achat_nouveau():
    if request.method == "POST":
        produit_id = request.form.get("produit_id", type=int)
        date_echeance = request.form.get("date_echeance")
        produit = Produit.query.get(produit_id)
        if not produit:
            flash("Produit introuvable.", "danger")
            return redirect(url_for("parent.achat_nouveau"))

        echeance = datetime.strptime(date_echeance, "%Y-%m-%d").date()
        obj = Objectif(
            utilisateur_id=current_user.id,
            type="achat",
            montant_total=produit.prix,
            montant_actuel=0,
            date_echeance=echeance,
            statut="actif",
            produit_id=produit.id,
        )
        db.session.add(obj)
        db.session.commit()
        log_action(current_user.telephone, "creation_objectif", f"objectif:{obj.id} (achat)")
        notifier(current_user.id, f"Objectif d'achat créé pour {produit.nom} — {produit.prix} FCFA")
        flash("Objectif d'achat créé.", "success")
        return redirect(url_for("parent.objectif_detail", objectif_id=obj.id))

    produits = Produit.query.all()
    return render_template("parent/achat_nouveau.html", produits=produits)


@parent_bp.route("/facture/nouveau", methods=["GET", "POST"])
@login_required
def facture_nouveau():
    if request.method == "POST":
        prestataire_id = request.form.get("prestataire_id", type=int)
        montant_estime = request.form.get("montant_estime", type=int)
        date_echeance = request.form.get("date_echeance")
        prestataire = Prestataire.query.get(prestataire_id)
        if not prestataire or not montant_estime:
            flash("Données de facture incomplètes.", "danger")
            return redirect(url_for("parent.facture_nouveau"))

        echeance = datetime.strptime(date_echeance, "%Y-%m-%d").date()
        obj = Objectif(
            utilisateur_id=current_user.id,
            type="facture",
            montant_total=montant_estime,
            montant_actuel=0,
            date_echeance=echeance,
            statut="actif",
            prestataire_id=prestataire.id,
        )
        db.session.add(obj)
        db.session.commit()
        log_action(current_user.telephone, "creation_objectif", f"objectif:{obj.id} (facture)")
        notifier(current_user.id, f"Objectif de facture créé pour {prestataire.nom} — {montant_estime} FCFA")
        flash("Objectif de facture créé.", "success")
        return redirect(url_for("parent.objectif_detail", objectif_id=obj.id))

    prestataires = Prestataire.query.all()
    return render_template("parent/facture_nouveau.html", prestataires=prestataires)


# ---------- Détail / prélèvement ----------

@parent_bp.route("/objectif/<int:objectif_id>")
@login_required
def objectif_detail(objectif_id):
    obj = Objectif.query.get_or_404(objectif_id)
    if obj.utilisateur_id != current_user.id:
        flash("Accès refusé.", "danger")
        return redirect(url_for("parent.dashboard"))
    montant_jour = montant_quotidien(obj.montant_total, obj.montant_actuel, obj.jours_restants)
    return render_template("parent/objectif_detail.html", objectif=obj, montant_jour=montant_jour)


@parent_bp.route("/objectif/<int:objectif_id>/prelever", methods=["POST"])
@login_required
def objectif_prelever(objectif_id):
    """Simule un prélèvement quotidien manuel (démo investisseurs)."""
    obj = Objectif.query.get_or_404(objectif_id)
    if obj.utilisateur_id != current_user.id or obj.statut != "actif":
        flash("Opération impossible.", "danger")
        return redirect(url_for("parent.dashboard"))

    restant = obj.solde_restant
    montant = min(
        montant_quotidien(obj.montant_total, obj.montant_actuel, obj.jours_restants), restant
    )
    if restant <= montant:
        montant = montant_dernier_prelevement(obj.montant_total, obj.montant_actuel)

    # Priorité au solde du portefeuille rechargé (Orange Money / Moov Money / Wave)
    if (current_user.solde_portefeuille or 0) >= montant:
        current_user.solde_portefeuille -= montant
        succes, message = True, "Débit depuis le portefeuille A Sara Doni Doni"
    else:
        succes, message = simuler_debit(current_user.telephone, montant)
    tx = Transaction(
        objectif_id=obj.id,
        type="prelevement",
        montant=montant,
        statut="succes" if succes else "echec",
    )
    db.session.add(tx)

    if succes:
        obj.montant_actuel += montant
        if obj.montant_actuel >= obj.montant_total:
            obj.statut = "atteint"
            notifier(current_user.id, "Objectif atteint ! Libération des fonds en cours.")
            _liberer_fonds(obj)
        else:
            notifier(current_user.id, f"Prélèvement de {montant} FCFA effectué avec succès.")
        flash(f"Prélèvement de {montant} FCFA réussi (réf. {tx.reference}).", "success")
    else:
        notifier(current_user.id, f"Échec du prélèvement : {message}")
        flash(f"Échec du prélèvement : {message}", "danger")

    db.session.commit()
    log_action(current_user.telephone, "prelevement", f"objectif:{obj.id}", tx.statut)
    return redirect(url_for("parent.objectif_detail", objectif_id=obj.id))


def _liberer_fonds(obj):
    """À 100%, les fonds sont libérés (école ou vendeur/prestataire) — §3.2/§3.3."""
    tx = Transaction(objectif_id=obj.id, type="paiement", montant=obj.montant_total, statut="succes")
    db.session.add(tx)
    obj.statut = "paye"


@parent_bp.route("/objectif/<int:objectif_id>/abandonner", methods=["POST"])
@login_required
def objectif_abandonner(objectif_id):
    """RG-04 — Annulation : conserve l'historique, applique 5% de frais."""
    obj = Objectif.query.get_or_404(objectif_id)
    if obj.utilisateur_id != current_user.id or obj.statut != "actif":
        flash("Opération impossible.", "danger")
        return redirect(url_for("parent.dashboard"))

    frais = frais_abandon(obj.montant_actuel)
    tx = Transaction(objectif_id=obj.id, type="annulation", montant=frais, statut="succes")
    db.session.add(tx)
    obj.statut = "abandonne"
    db.session.commit()
    log_action(current_user.telephone, "abandon_objectif", f"objectif:{obj.id}")
    notifier(current_user.id, f"Objectif abandonné. Frais retenus : {frais} FCFA.")
    flash(f"Objectif abandonné. Frais de {frais} FCFA retenus (5%).", "warning")
    return redirect(url_for("parent.dashboard"))


# ---------- Portefeuille & rechargement mobile money (Orange Money / Moov Money / Wave) ----------

@parent_bp.route("/portefeuille")
@login_required
def portefeuille():
    if not _require_utilisateur():
        return redirect(url_for("auth.connexion"))
    rechargements = current_user.rechargements[:20]
    return render_template(
        "parent/portefeuille.html", rechargements=rechargements, operateurs=OPERATEURS
    )


@parent_bp.route("/portefeuille/recharger", methods=["GET", "POST"])
@login_required
def recharge_nouveau():
    if request.method == "POST":
        operateur = request.form.get("operateur")
        montant = request.form.get("montant", type=int)
        telephone = request.form.get("telephone", "").strip() or current_user.telephone

        if operateur not in OPERATEURS:
            flash("Veuillez choisir un opérateur mobile money.", "danger")
            return redirect(url_for("parent.recharge_nouveau"))
        if not montant or montant < 100:
            flash("Montant invalide (minimum 100 FCFA).", "danger")
            return redirect(url_for("parent.recharge_nouveau"))

        recharge = Rechargement(
            utilisateur_id=current_user.id, operateur=operateur,
            telephone=telephone, montant=montant, statut="en_attente",
        )
        db.session.add(recharge)
        db.session.commit()
        log_action(current_user.telephone, "rechargement_initie", f"rechargement:{recharge.id}")
        return redirect(url_for("parent.recharge_attente", recharge_id=recharge.id))

    return render_template(
        "parent/recharge_nouveau.html", operateurs=OPERATEURS, telephone=current_user.telephone
    )


@parent_bp.route("/portefeuille/recharger/<int:recharge_id>/attente")
@login_required
def recharge_attente(recharge_id):
    recharge = Rechargement.query.get_or_404(recharge_id)
    if recharge.utilisateur_id != current_user.id:
        flash("Accès refusé.", "danger")
        return redirect(url_for("parent.portefeuille"))
    if recharge.statut != "en_attente":
        return redirect(url_for("parent.portefeuille"))
    operateur = OPERATEURS[recharge.operateur]
    return render_template(
        "parent/recharge_attente.html", recharge=recharge, operateur=operateur
    )


@parent_bp.route("/portefeuille/recharger/<int:recharge_id>/confirmer", methods=["POST"])
@login_required
def recharge_confirmer(recharge_id):
    """Simule la confirmation opérateur (push USSD/app) déclenchée par l'utilisateur
    depuis son téléphone — ici actionnée manuellement pour les besoins de la démo."""
    recharge = Rechargement.query.get_or_404(recharge_id)
    if recharge.utilisateur_id != current_user.id:
        flash("Accès refusé.", "danger")
        return redirect(url_for("parent.portefeuille"))
    if recharge.statut != "en_attente":
        return redirect(url_for("parent.portefeuille"))

    succes, message = simuler_confirmation_rechargement(
        recharge.operateur, recharge.telephone, recharge.montant,
        forcer_echec=(request.form.get("forcer") == "echec"),
    )
    recharge.statut = "succes" if succes else "echec"
    recharge.date_confirmation = datetime.utcnow()

    if succes:
        current_user.solde_portefeuille = (current_user.solde_portefeuille or 0) + recharge.montant
        notifier(current_user.id, f"Rechargement de {recharge.montant} FCFA réussi via {OPERATEURS[recharge.operateur]['label']}.")
        flash(f"Rechargement de {recharge.montant} FCFA effectué avec succès.", "success")
    else:
        notifier(current_user.id, f"Échec du rechargement : {message}")
        flash(f"Échec du rechargement : {message}", "danger")

    db.session.commit()
    log_action(current_user.telephone, "rechargement_confirme", f"rechargement:{recharge.id}", recharge.statut)
    return redirect(url_for("parent.portefeuille"))


# ---------- API JSON (§4.1) ----------

@parent_bp.route("/api/user/solde")
@login_required
def api_solde():
    total = sum(o.montant_actuel for o in current_user.objectifs)
    return jsonify({"solde": total})


@parent_bp.route("/api/objectif/creer", methods=["POST"])
@login_required
def api_creer_objectif():
    data = request.get_json(silent=True) or {}
    try:
        obj = Objectif(
            utilisateur_id=current_user.id,
            type=data["type"],
            montant_total=int(data["montant_total"]),
            date_echeance=datetime.strptime(data["date_echeance"], "%Y-%m-%d").date(),
            statut="actif",
            ecole_id=data.get("ecole_id"),
            classe_id=data.get("classe_id"),
            produit_id=data.get("produit_id"),
            prestataire_id=data.get("prestataire_id"),
        )
    except (KeyError, ValueError):
        return jsonify({"erreur": "données invalides"}), 400
    db.session.add(obj)
    db.session.commit()
    return jsonify({"objectif_id": obj.id}), 201


@parent_bp.route("/api/prelevement/simuler", methods=["POST"])
@login_required
def api_simuler_prelevement():
    data = request.get_json(silent=True) or {}
    obj = Objectif.query.get(data.get("objectif_id"))
    if not obj or obj.utilisateur_id != current_user.id:
        return jsonify({"erreur": "objectif introuvable"}), 404

    montant = montant_quotidien(obj.montant_total, obj.montant_actuel, obj.jours_restants)
    succes, message = simuler_debit(current_user.telephone, montant)
    tx = Transaction(objectif_id=obj.id, type="prelevement", montant=montant,
                      statut="succes" if succes else "echec")
    db.session.add(tx)
    if succes:
        obj.montant_actuel += montant
    db.session.commit()
    return jsonify({"succes": succes, "message": message, "montant": montant, "reference": tx.reference})


@parent_bp.route("/api/transactions")
@login_required
def api_transactions():
    objectif_ids = [o.id for o in current_user.objectifs]
    txs = Transaction.query.filter(Transaction.objectif_id.in_(objectif_ids)).order_by(
        Transaction.date.desc()
    ).all()
    return jsonify([
        {
            "id": t.id, "objectif_id": t.objectif_id, "type": t.type,
            "montant": t.montant, "statut": t.statut, "reference": t.reference,
            "date": t.date.isoformat(),
        } for t in txs
    ])


@parent_bp.route("/support", methods=["GET", "POST"])
@login_required
def support():
    if not _require_utilisateur():
        return redirect(url_for("auth.connexion"))
    return vue_support_acteur("utilisateur", current_user.id, titre="Support — Mon compte", identifiant_audit=current_user.telephone)
