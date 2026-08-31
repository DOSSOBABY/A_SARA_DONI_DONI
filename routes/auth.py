import datetime
import jwt
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, jsonify
from flask_login import login_user, logout_user, login_required, current_user

from models import db, Utilisateur, Ecole, Vendeur, Admin, Agent
from services.audit import log_action

auth_bp = Blueprint("auth", __name__)


# ---------- Pages web ----------

@auth_bp.route("/inscription", methods=["GET", "POST"])
def inscription():
    if request.method == "POST":
        role = request.form.get("role")
        telephone = request.form.get("telephone", "").strip()
        mot_de_passe = request.form.get("mot_de_passe", "")
        nom = request.form.get("nom", "").strip()

        if not telephone or not mot_de_passe or not nom:
            flash("Tous les champs sont requis.", "danger")
            return redirect(url_for("auth.inscription"))

        if role in ("parent", "client"):
            if Utilisateur.query.filter_by(telephone=telephone).first():
                flash("Ce numéro de téléphone est déjà utilisé.", "danger")
                return redirect(url_for("auth.inscription"))
            u = Utilisateur(nom=nom, telephone=telephone, role=role)
            u.set_password(mot_de_passe)
            db.session.add(u)
            db.session.commit()
            log_action(telephone, "inscription", f"utilisateur:{u.id}")
            login_user(u)
            flash("Bienvenue sur A Sara Doni Doni !", "success")
            return redirect(url_for("parent.dashboard"))

        elif role == "vendeur":
            if Vendeur.query.filter_by(telephone=telephone).first():
                flash("Ce numéro de téléphone est déjà utilisé.", "danger")
                return redirect(url_for("auth.inscription"))
            v = Vendeur(nom_commerce=nom, telephone=telephone,
                        categorie=request.form.get("categorie", ""))
            v.set_password(mot_de_passe)
            db.session.add(v)
            db.session.commit()
            log_action(telephone, "inscription", f"vendeur:{v.id}")
            login_user(v)
            flash("Compte vendeur créé.", "success")
            return redirect(url_for("vendeur.dashboard"))

        flash("Rôle invalide pour l'auto-inscription.", "danger")
        return redirect(url_for("auth.inscription"))

    return render_template("auth/inscription.html")


@auth_bp.route("/connexion", methods=["GET", "POST"])
def connexion():
    if request.method == "POST":
        role = request.form.get("role")
        identifiant = request.form.get("identifiant", "").strip()
        mot_de_passe = request.form.get("mot_de_passe", "")

        model_map = {
            "parent": Utilisateur,
            "client": Utilisateur,
            "ecole": Ecole,
            "vendeur": Vendeur,
            "admin": Admin,
            "agent": Agent,
        }
        Model = model_map.get(role)
        if Model is None:
            flash("Rôle invalide.", "danger")
            return redirect(url_for("auth.connexion"))

        lookup_field = "code" if role == "ecole" else "telephone"
        entity = Model.query.filter_by(**{lookup_field: identifiant}).first()

        if role == "agent" and entity and not entity.actif:
            flash("Ce compte agent a été désactivé. Contactez un administrateur.", "danger")
            return redirect(url_for("auth.connexion"))

        if entity and entity.check_password(mot_de_passe):
            login_user(entity)
            log_action(identifiant, "connexion", role)
            dest = {
                "parent": "parent.dashboard",
                "client": "parent.dashboard",
                "ecole": "ecole.dashboard",
                "vendeur": "vendeur.dashboard",
                "admin": "admin.dashboard",
                "agent": "agent.dashboard",
            }[role]
            return redirect(url_for(dest))

        flash("Identifiants incorrects.", "danger")
        return redirect(url_for("auth.connexion"))

    return render_template("auth/connexion.html")


@auth_bp.route("/deconnexion")
@login_required
def deconnexion():
    logout_user()
    flash("Vous êtes déconnecté.", "info")
    return redirect(url_for("main.accueil"))


@auth_bp.route("/mot-de-passe-oublie", methods=["GET", "POST"])
def mot_de_passe_oublie():
    """Réinitialisation par OTP SMS simulé à 4 chiffres (MVP)."""
    if request.method == "POST":
        flash("Code OTP simulé envoyé : 1234 (démo MVP, aucun SMS réel).", "info")
        return redirect(url_for("auth.connexion"))
    return render_template("auth/otp.html")


# ---------- API JSON (JWT) — cf. cahier des charges §4.1 ----------

def _generer_jwt(sujet, role):
    payload = {
        "sub": sujet,
        "role": role,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(
            minutes=current_app.config["JWT_EXP_MINUTES"]
        ),
    }
    return jwt.encode(payload, current_app.config["JWT_SECRET"], algorithm="HS256")


@auth_bp.route("/api/auth/register", methods=["POST"])
def api_register():
    data = request.get_json(silent=True) or {}
    telephone = data.get("telephone")
    mot_de_passe = data.get("mot_de_passe")
    nom = data.get("nom")
    role = data.get("role", "parent")

    if not telephone or not mot_de_passe or not nom:
        return jsonify({"erreur": "champs manquants"}), 400
    if Utilisateur.query.filter_by(telephone=telephone).first():
        return jsonify({"erreur": "téléphone déjà utilisé"}), 409

    u = Utilisateur(nom=nom, telephone=telephone, role=role)
    u.set_password(mot_de_passe)
    db.session.add(u)
    db.session.commit()
    token = _generer_jwt(str(u.id), role)
    return jsonify({"token": token, "utilisateur_id": u.id}), 201


@auth_bp.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    telephone = data.get("telephone")
    mot_de_passe = data.get("mot_de_passe")

    u = Utilisateur.query.filter_by(telephone=telephone).first()
    if not u or not u.check_password(mot_de_passe):
        return jsonify({"erreur": "identifiants invalides"}), 401

    token = _generer_jwt(str(u.id), u.role)
    return jsonify({"token": token, "utilisateur_id": u.id})
