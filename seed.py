"""Peuple la base avec des données de démonstration pour la présentation investisseurs.

Utilisation : python seed.py
"""
from datetime import date, datetime, timedelta

from app import create_app
from models import (
    db, Utilisateur, Ecole, Classe, Vendeur, Produit, ProduitImage, Prestataire,
    Objectif, Transaction, Rechargement, Conversation, MessageSupport, Admin, Agent,
)

app = create_app()

with app.app_context():
    db.drop_all()
    db.create_all()

    # --- Admin ---
    admin = Admin(nom="Administrateur ASDD", telephone="70000000")
    admin.set_password("admin123")
    db.session.add(admin)

    # --- Agent support (rôle distinct, accès limité à la messagerie) ---
    agent = Agent(nom="Fatoumata Koné", telephone="71000000", actif=True)
    agent.set_password("agent123")
    db.session.add(agent)

    # --- Écoles ---
    ecole1 = Ecole(nom="Groupe Scolaire Les Pédagogues", code="ECOLE-001", adresse="Badalabougou, Bamako")
    ecole1.set_password("ecole123")
    ecole2 = Ecole(nom="Complexe Scolaire Étoile du Sahel", code="ECOLE-002", adresse="Hamdallaye, Bamako")
    ecole2.set_password("ecole123")
    db.session.add_all([ecole1, ecole2])
    db.session.flush()

    classes = [
        Classe(nom="CI", frais_annuels=150000, ecole_id=ecole1.id),
        Classe(nom="CP", frais_annuels=160000, ecole_id=ecole1.id),
        Classe(nom="6ème", frais_annuels=250000, ecole_id=ecole1.id),
        Classe(nom="Terminale", frais_annuels=300000, ecole_id=ecole2.id),
        Classe(nom="3ème", frais_annuels=220000, ecole_id=ecole2.id),
    ]
    db.session.add_all(classes)

    # --- Vendeurs & produits ---
    vendeur1 = Vendeur(nom_commerce="Électro Bamako", categorie="Électroménager",
                        telephone="76111111", adresse="Marché de Médine")
    vendeur1.set_password("vendeur123")
    vendeur2 = Vendeur(nom_commerce="Moto Sahel", categorie="Deux-roues",
                        telephone="76222222", adresse="Route de Sotuba")
    vendeur2.set_password("vendeur123")
    db.session.add_all([vendeur1, vendeur2])
    db.session.flush()

    produits = [
        Produit(nom="Réfrigérateur 220L", prix=175000, vendeur_id=vendeur1.id,
                description="Réfrigérateur combiné 220L, classe énergétique A, garantie 2 ans."),
        Produit(nom="Téléviseur 43 pouces", prix=140000, vendeur_id=vendeur1.id,
                description="Téléviseur LED Full HD 43\", 3 ports HDMI, Smart TV."),
        Produit(nom="Moto Jakarta 125cc", prix=650000, vendeur_id=vendeur2.id,
                description="Moto 125cc neuve, idéale pour les trajets urbains, garantie constructeur 1 an."),
    ]
    db.session.add_all(produits)
    db.session.flush()

    # Images mock (illustrations maison, alignées à la charte graphique)
    images_mock = [
        (produits[0].id, "img/produits/refrigerateur.svg"),
        (produits[1].id, "img/produits/televiseur.svg"),
        (produits[2].id, "img/produits/moto.svg"),
    ]
    for produit_id, chemin in images_mock:
        db.session.add(ProduitImage(produit_id=produit_id, chemin=chemin, ordre=0))

    # --- Prestataires (factures) ---
    prestataires = [
        Prestataire(nom="EDM-SA (Électricité)", type="electricite"),
        Prestataire(nom="SOMAPEP (Eau)", type="eau"),
        Prestataire(nom="Orange Mali (Internet)", type="internet"),
    ]
    db.session.add_all(prestataires)
    db.session.flush()

    # --- Utilisateur de démo (parent) ---
    parent = Utilisateur(nom="Aminata Diarra", telephone="79000000", role="parent",
                          solde_portefeuille=15000)
    parent.set_password("parent123")
    db.session.add(parent)
    db.session.flush()

    # Historique de rechargements mobile money (démonstration)
    db.session.add_all([
        Rechargement(utilisateur_id=parent.id, operateur="orange_money", telephone="79000000",
                     montant=10000, statut="succes",
                     date_creation=datetime.utcnow() - timedelta(days=6),
                     date_confirmation=datetime.utcnow() - timedelta(days=6)),
        Rechargement(utilisateur_id=parent.id, operateur="wave", telephone="79000000",
                     montant=5000, statut="succes",
                     date_creation=datetime.utcnow() - timedelta(days=2),
                     date_confirmation=datetime.utcnow() - timedelta(days=2)),
        Rechargement(utilisateur_id=parent.id, operateur="moov_money", telephone="79000000",
                     montant=2000, statut="echec",
                     date_creation=datetime.utcnow() - timedelta(hours=5),
                     date_confirmation=datetime.utcnow() - timedelta(hours=5)),
    ])

    # Objectif ECOLI WARI en cours
    obj1 = Objectif(
        utilisateur_id=parent.id, type="ecoli_wari",
        montant_total=classes[2].frais_annuels, montant_actuel=95000,
        date_echeance=date.today() + timedelta(days=45),
        statut="actif", ecole_id=ecole1.id, classe_id=classes[2].id,
    )
    # Objectif achat déjà payé (pour illustrer le parcours complet)
    obj2 = Objectif(
        utilisateur_id=parent.id, type="achat",
        montant_total=produits[1].prix, montant_actuel=produits[1].prix,
        date_echeance=date.today() - timedelta(days=5),
        statut="paye", produit_id=produits[1].id,
    )
    db.session.add_all([obj1, obj2])
    db.session.flush()

    db.session.add_all([
        Transaction(objectif_id=obj1.id, type="prelevement", montant=25000, statut="succes"),
        Transaction(objectif_id=obj1.id, type="prelevement", montant=30000, statut="succes"),
        Transaction(objectif_id=obj1.id, type="prelevement", montant=40000, statut="succes"),
        Transaction(objectif_id=obj2.id, type="prelevement", montant=140000, statut="succes"),
        Transaction(objectif_id=obj2.id, type="paiement", montant=140000, statut="succes"),
    ])

    db.session.commit()

    # --- Conversations de support (démonstration des 3 boîtes séparées) ---
    conv_parent = Conversation(type_acteur="utilisateur", acteur_id=parent.id)
    conv_ecole = Conversation(type_acteur="ecole", acteur_id=ecole1.id)
    conv_vendeur = Conversation(type_acteur="vendeur", acteur_id=vendeur1.id)
    db.session.add_all([conv_parent, conv_ecole, conv_vendeur])
    db.session.flush()

    db.session.add_all([
        MessageSupport(conversation_id=conv_parent.id, auteur="acteur",
                       contenu="Bonjour, mon prélèvement d'hier n'apparaît pas dans l'historique, pouvez-vous vérifier ?",
                       date_envoi=datetime.utcnow() - timedelta(hours=20), lu_par_admin=True),
        MessageSupport(conversation_id=conv_parent.id, auteur="admin",
                       contenu="Bonjour Aminata, c'est corrigé — le prélèvement de 25 000 FCFA est bien enregistré. Merci de votre patience.",
                       date_envoi=datetime.utcnow() - timedelta(hours=18), lu_par_acteur=False),

        MessageSupport(conversation_id=conv_ecole.id, auteur="acteur",
                       contenu="Bonjour, pouvons-nous ajouter une classe de Terminale pour la rentrée prochaine ?",
                       date_envoi=datetime.utcnow() - timedelta(days=1), lu_par_admin=False),

        MessageSupport(conversation_id=conv_vendeur.id, auteur="acteur",
                       contenu="Bonjour, un client me dit que son paiement pour le réfrigérateur est bloqué à 90%.",
                       date_envoi=datetime.utcnow() - timedelta(hours=3), lu_par_admin=False),
    ])

    db.session.commit()

    print("Base de données initialisée avec les données de démonstration.")
    print("--- Comptes de démonstration ---")
    print("Parent   : téléphone 79000000 / mot de passe parent123")
    print("École    : code ECOLE-001 / mot de passe ecole123")
    print("Vendeur  : téléphone 76111111 / mot de passe vendeur123")
    print("Admin    : téléphone 70000000 / mot de passe admin123")
    print("Agent    : téléphone 71000000 / mot de passe agent123 (accès support uniquement)")
