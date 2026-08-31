# A Sara Doni Doni — Maquette MVP

Maquette fonctionnelle de démonstration pour présentation investisseurs, basée sur
le Dossier Technique & Cahier des Charges v1.0 (Août 2026).

⚠️ **Il s'agit d'une maquette de démonstration.** Le mobile money (Orange Money /
Moov Money) est simulé (mock), aucun fonds réel n'est manipulé. Hors périmètre
du MVP : intégrations mobile money réelles, application mobile native, IA/scoring
(cf. cahier des charges §1.4).

## Fonctionnalités incluses

- Authentification par rôle : Parent/Client, École, Vendeur, Admin (sessions web + API JWT)
- **ECOLI WARI** : épargne scolaire avec calcul automatique du montant quotidien
- **A Sara Doni Doni** : objectifs d'achat (sélection visuelle avec photos et récapitulatif de paiement) et de facture
- **Rechargement mobile money** (Orange Money / Moov Money / Wave) : parcours calqué sur les sites de paris sportifs maliens — choix opérateur, montant, numéro, puis confirmation façon push USSD/app. Le portefeuille rechargé est utilisé en priorité lors des prélèvements quotidiens.
- **Analytics admin** (aide à la décision) : répartition des usages par type d'objectif, top écoles/produits/prestataires, taux d'abandon et de réussite, opérateur mobile money le plus utilisé, croissance des inscriptions — avec **filtres de période** (7j/30j/90j/tout) et **export CSV** (objectifs, transactions, rechargements)
- **Journal d'audit complet** (RG-05) : page dédiée avec filtres par action/acteur, trace désormais aussi les échanges de la messagerie support
- **Messagerie support** : boîtes séparées par type d'acteur (École / Vendeur / Parent-Client) côté admin, fil de discussion type chat, badge de messages non lus mis à jour en direct (polling) avec déclenchement de notification navigateur
- **Upload d'images produit** côté vendeur (plusieurs photos par produit, avec validation de taille min/max et de format)
- Navigation "Mon espace" toujours accessible une fois connecté, quel que soit le rôle
- Tableaux de bord Parent, École, Vendeur, Admin — avec graphiques (Chart.js), jauges d'épargne circulaires et suivi des rechargements
- Simulation du parcours USSD *144#
- API mock mobile money (`/mock/solde`, `/mock/debit`)
- Job de prélèvement quotidien automatisé (`prelevement_job.py`)
- Règles de gestion RG-01 à RG-05 (calcul, échéance, idempotence, annulation, audit)
- Charte graphique du cahier des charges (couleurs, polices Poppins/Lato) + identité visuelle signature (jauges circulaires, motif géométrique)
- Assets front-end (Bootstrap, icônes, polices, Chart.js) embarqués en local — fonctionne sans connexion internet stable, cohérent avec le contexte malien

## Installation et lancement en local

Prérequis : Python 3.10+

```bash
# 1. Se placer dans le dossier du projet
cd asdd

# 2. Créer un environnement virtuel (recommandé)
python3 -m venv venv
source venv/bin/activate        # Windows : venv\Scripts\activate

# 3. Installer les dépendances
pip install -r requirements.txt

# 4. Initialiser la base de données avec des données de démonstration
python seed.py

# 5. Lancer l'application
python app.py
```

L'application est accessible sur **http://localhost:5000**

## Comptes de démonstration (après `python seed.py`)

| Rôle    | Identifiant       | Mot de passe |
|---------|-------------------|--------------|
| Parent  | 79000000          | parent123    |
| École   | ECOLE-001         | ecole123     |
| Vendeur | 76111111          | vendeur123   |
| Admin   | 70000000          | admin123     |

## Parcours de démonstration suggéré (pitch investisseurs)

1. **Page d'accueil** → présentation du concept
2. **Connexion Parent** (79000000 / parent123) → tableau de bord avec objectifs en cours
3. **Créer un objectif ECOLI WARI** → sélection école/classe → calcul auto du montant quotidien
4. **Recharger le portefeuille** → choisir Orange Money / Moov Money / Wave → montant → confirmation façon push USSD
5. **Simuler un prélèvement** → le portefeuille rechargé est débité en priorité → historique des transactions
6. **Créer un objectif d'achat** → grille visuelle des produits avec photo, prix et récapitulatif avant validation
7. **Simulation USSD** (`/ussd`) → montrer l'accessibilité même sans smartphone
8. **Connexion Vendeur** (76111111 / vendeur123) → ajouter un produit avec photos
9. **Connexion École** (ECOLE-001 / ecole123) → vue des paiements reçus avec graphique
10. **Connexion Admin** (70000000 / admin123) → supervision globale, page Analytics (aide à la décision), boîtes de support par type d'acteur

## Structure du projet

```
asdd/
├── app.py                  # Point d'entrée Flask
├── config.py                # Configuration
├── models.py                 # Modèles SQLAlchemy
├── seed.py                    # Données de démonstration
├── prelevement_job.py          # Job de prélèvement quotidien
├── requirements.txt
├── Dockerfile
├── routes/                     # Blueprints (auth, parent, ecole, vendeur, admin, mock, ussd)
├── services/                    # Logique métier (calcul épargne, paiements mock, notifications, audit)
├── templates/                    # Vues Jinja2 (Bootstrap 5)
├── static/                        # CSS / JS
└── tests/                          # Tests unitaires (pytest)
```

## Lancer les tests

```bash
pip install pytest
pytest tests/
```

## Déploiement (production cible, hors MVP démo)

```bash
docker build -t asdd .
docker run -p 5000:5000 asdd
```

En production : PostgreSQL au lieu de SQLite, HTTPS, secrets hors code source,
Nginx + Gunicorn, sauvegardes, supervision (cf. cahier des charges §11.2).

## Ce que cette maquette NE couvre PAS (hors périmètre)

- Connexions réelles Orange Money / Moov Money / Wave (agrégateur de paiement, contrats opérateurs)
- Application mobile native
- IA, scoring avancé
- Conformité réglementaire BCEAO/UEMOA (validation juridique requise avant lancement commercial)
- Vrai push serveur (FCM/APNs/webpush) : les notifications de support sont déclenchées par sondage
  régulier du navigateur (polling toutes les 15s) tant que l'onglet est ouvert — pas un push serveur
  qui fonctionnerait application fermée. À remplacer par un vrai service de push en production.

## Licence / Confidentialité

Document et code confidentiels — usage interne et présentation investisseurs uniquement.
