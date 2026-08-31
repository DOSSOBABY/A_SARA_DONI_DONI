from datetime import datetime
import uuid

from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


def new_ref():
    return uuid.uuid4().hex[:12].upper()


class Utilisateur(UserMixin, db.Model):
    """Parent / Client (RG cf. cahier des charges §5.1)"""

    __tablename__ = "utilisateur"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(120), nullable=False)
    telephone = db.Column(db.String(20), unique=True, nullable=False)
    mot_de_passe_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="parent")  # parent | client
    solde_portefeuille = db.Column(db.Integer, default=0)  # solde rechargé via mobile money
    date_creation = db.Column(db.DateTime, default=datetime.utcnow)

    objectifs = db.relationship("Objectif", backref="utilisateur", lazy=True)
    notifications = db.relationship("Notification", backref="utilisateur", lazy=True)
    rechargements = db.relationship(
        "Rechargement", backref="utilisateur", lazy=True,
        order_by="Rechargement.date_creation.desc()"
    )

    def set_password(self, pwd):
        self.mot_de_passe_hash = generate_password_hash(pwd)

    def check_password(self, pwd):
        return check_password_hash(self.mot_de_passe_hash, pwd)

    def get_id(self):
        return f"utilisateur:{self.id}"


class Ecole(UserMixin, db.Model):
    __tablename__ = "ecole"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(150), nullable=False)
    code = db.Column(db.String(30), unique=True, nullable=False)
    mot_de_passe_hash = db.Column(db.String(255), nullable=False)
    adresse = db.Column(db.String(255))

    classes = db.relationship("Classe", backref="ecole", lazy=True)

    def set_password(self, pwd):
        self.mot_de_passe_hash = generate_password_hash(pwd)

    def check_password(self, pwd):
        return check_password_hash(self.mot_de_passe_hash, pwd)

    def get_id(self):
        return f"ecole:{self.id}"


class Classe(db.Model):
    __tablename__ = "classe"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(80), nullable=False)
    frais_annuels = db.Column(db.Integer, nullable=False)  # FCFA entiers
    ecole_id = db.Column(db.Integer, db.ForeignKey("ecole.id"), nullable=False)


class Vendeur(UserMixin, db.Model):
    __tablename__ = "vendeur"

    id = db.Column(db.Integer, primary_key=True)
    nom_commerce = db.Column(db.String(150), nullable=False)
    categorie = db.Column(db.String(80))
    telephone = db.Column(db.String(20), unique=True, nullable=False)
    mot_de_passe_hash = db.Column(db.String(255), nullable=False)
    adresse = db.Column(db.String(255))

    produits = db.relationship("Produit", backref="vendeur", lazy=True)

    def set_password(self, pwd):
        self.mot_de_passe_hash = generate_password_hash(pwd)

    def check_password(self, pwd):
        return check_password_hash(self.mot_de_passe_hash, pwd)

    def get_id(self):
        return f"vendeur:{self.id}"


class Produit(db.Model):
    __tablename__ = "produit"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(150), nullable=False)
    prix = db.Column(db.Integer, nullable=False)
    description = db.Column(db.String(500))
    vendeur_id = db.Column(db.Integer, db.ForeignKey("vendeur.id"), nullable=False)

    images = db.relationship(
        "ProduitImage", backref="produit", lazy=True,
        order_by="ProduitImage.ordre", cascade="all, delete-orphan"
    )

    @property
    def image_principale(self):
        return self.images[0] if self.images else None


class ProduitImage(db.Model):
    __tablename__ = "produit_image"

    id = db.Column(db.Integer, primary_key=True)
    produit_id = db.Column(db.Integer, db.ForeignKey("produit.id"), nullable=False)
    chemin = db.Column(db.String(255), nullable=False)  # chemin relatif sous /static
    ordre = db.Column(db.Integer, default=0)
    date_ajout = db.Column(db.DateTime, default=datetime.utcnow)


class Prestataire(db.Model):
    __tablename__ = "prestataire"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(150), nullable=False)
    type = db.Column(db.String(80))  # ex: electricite, eau, internet...


class Objectif(db.Model):
    __tablename__ = "objectif"

    id = db.Column(db.Integer, primary_key=True)
    utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateur.id"), nullable=False)
    type = db.Column(db.String(20), nullable=False)  # ecoli_wari | achat | facture
    montant_total = db.Column(db.Integer, nullable=False)
    montant_actuel = db.Column(db.Integer, default=0)
    date_debut = db.Column(db.DateTime, default=datetime.utcnow)
    date_echeance = db.Column(db.Date, nullable=False)
    statut = db.Column(db.String(20), default="actif")  # actif|atteint|paye|abandonne|alerte
    ecole_id = db.Column(db.Integer, db.ForeignKey("ecole.id"), nullable=True)
    classe_id = db.Column(db.Integer, db.ForeignKey("classe.id"), nullable=True)
    produit_id = db.Column(db.Integer, db.ForeignKey("produit.id"), nullable=True)
    prestataire_id = db.Column(db.Integer, db.ForeignKey("prestataire.id"), nullable=True)

    transactions = db.relationship("Transaction", backref="objectif", lazy=True,
                                    order_by="Transaction.date.desc()")
    ecole = db.relationship("Ecole")
    classe = db.relationship("Classe")
    produit = db.relationship("Produit")
    prestataire = db.relationship("Prestataire")

    @property
    def solde_restant(self):
        return max(0, self.montant_total - self.montant_actuel)

    @property
    def progression_pct(self):
        if self.montant_total <= 0:
            return 0
        return min(100, round(self.montant_actuel / self.montant_total * 100))

    @property
    def jours_restants(self):
        delta = (self.date_echeance - datetime.utcnow().date()).days
        return max(1, delta)


class Transaction(db.Model):
    __tablename__ = "transaction"

    id = db.Column(db.Integer, primary_key=True)
    objectif_id = db.Column(db.Integer, db.ForeignKey("objectif.id"), nullable=False)
    type = db.Column(db.String(20), nullable=False)  # prelevement|paiement|annulation
    montant = db.Column(db.Integer, nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    statut = db.Column(db.String(20), nullable=False)  # succes|echec
    reference = db.Column(db.String(24), unique=True, default=new_ref)  # RG-03 idempotence


class Rechargement(db.Model):
    """Dépôt (top-up) du portefeuille via mobile money — Orange Money / Moov Money / Wave.

    Reproduit le parcours standard des sites de paris sportifs maliens :
    choix opérateur → montant → numéro → confirmation façon push USSD/app.
    """

    __tablename__ = "rechargement"

    id = db.Column(db.Integer, primary_key=True)
    utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateur.id"), nullable=False)
    operateur = db.Column(db.String(20), nullable=False)  # orange_money | moov_money | wave
    telephone = db.Column(db.String(20), nullable=False)
    montant = db.Column(db.Integer, nullable=False)
    statut = db.Column(db.String(20), default="en_attente")  # en_attente|succes|echec
    reference = db.Column(db.String(24), unique=True, default=new_ref)
    date_creation = db.Column(db.DateTime, default=datetime.utcnow)
    date_confirmation = db.Column(db.DateTime, nullable=True)


class Conversation(db.Model):
    """Boîte de support — une conversation par acteur (école, vendeur, parent/client)
    avec l'équipe A Sara Doni Doni. Chaque type d'acteur a sa propre boîte côté admin."""

    __tablename__ = "conversation"

    id = db.Column(db.Integer, primary_key=True)
    type_acteur = db.Column(db.String(20), nullable=False)  # utilisateur | ecole | vendeur
    acteur_id = db.Column(db.Integer, nullable=False)
    sujet = db.Column(db.String(150))
    date_creation = db.Column(db.DateTime, default=datetime.utcnow)
    derniere_activite = db.Column(db.DateTime, default=datetime.utcnow)

    messages = db.relationship(
        "MessageSupport", backref="conversation", lazy=True,
        order_by="MessageSupport.date_envoi", cascade="all, delete-orphan"
    )

    @property
    def dernier_message(self):
        return self.messages[-1] if self.messages else None

    @property
    def non_lus_admin(self):
        return sum(1 for m in self.messages if m.auteur == "acteur" and not m.lu_par_admin)

    @property
    def non_lus_acteur(self):
        return sum(1 for m in self.messages if m.auteur == "admin" and not m.lu_par_acteur)


class MessageSupport(db.Model):
    __tablename__ = "message_support"

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey("conversation.id"), nullable=False)
    auteur = db.Column(db.String(10), nullable=False)  # admin | acteur
    contenu = db.Column(db.Text, nullable=False)
    date_envoi = db.Column(db.DateTime, default=datetime.utcnow)
    lu_par_admin = db.Column(db.Boolean, default=False)
    lu_par_acteur = db.Column(db.Boolean, default=False)


class Notification(db.Model):
    __tablename__ = "notification"

    id = db.Column(db.Integer, primary_key=True)
    utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateur.id"), nullable=False)
    message = db.Column(db.String(255), nullable=False)
    date_envoi = db.Column(db.DateTime, default=datetime.utcnow)
    lu = db.Column(db.Boolean, default=False)


class Admin(UserMixin, db.Model):
    __tablename__ = "admin"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(120), nullable=False)
    telephone = db.Column(db.String(20), unique=True, nullable=False)
    mot_de_passe_hash = db.Column(db.String(255), nullable=False)

    def set_password(self, pwd):
        self.mot_de_passe_hash = generate_password_hash(pwd)

    def check_password(self, pwd):
        return check_password_hash(self.mot_de_passe_hash, pwd)

    def get_id(self):
        return f"admin:{self.id}"


class Agent(UserMixin, db.Model):
    """Agent support — rôle distinct de l'admin : accès uniquement à la messagerie
    support (les 3 boîtes), aucun accès aux finances, à l'analytics ni à l'audit.
    Créé et activé/désactivé par un admin (cf. séparation des responsabilités)."""

    __tablename__ = "agent"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(120), nullable=False)
    telephone = db.Column(db.String(20), unique=True, nullable=False)
    mot_de_passe_hash = db.Column(db.String(255), nullable=False)
    actif = db.Column(db.Boolean, default=True)
    date_creation = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, pwd):
        self.mot_de_passe_hash = generate_password_hash(pwd)

    def check_password(self, pwd):
        return check_password_hash(self.mot_de_passe_hash, pwd)

    def get_id(self):
        return f"agent:{self.id}"


class AuditLog(db.Model):
    """RG-05 — Audit : traçabilité des opérations sensibles."""

    __tablename__ = "audit_log"

    id = db.Column(db.Integer, primary_key=True)
    acteur = db.Column(db.String(120))
    action = db.Column(db.String(120))
    objet = db.Column(db.String(120))
    resultat = db.Column(db.String(20))
    horodatage = db.Column(db.DateTime, default=datetime.utcnow)
