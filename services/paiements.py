"""Service de paiement mock — simule le mobile money (Orange Money / Moov Money / Wave).

Pour le MVP, aucun appel réel n'est effectué (cf. cahier des charges §6.1
et §1.4 hors périmètre). Le solde mock est simulé en mémoire/DB.
"""
import random

# Solde de démonstration par défaut (§6.1 : ex. 50 000 FCFA)
SOLDE_MOCK_DEFAUT = 50000

# Opérateurs mobile money visés pour le rechargement (cf. démonstration investisseurs)
OPERATEURS = {
    "orange_money": {
        "label": "Orange Money",
        "couleur": "#FF6600",
        "instruction": "Vous allez recevoir une notification Orange Money. "
                       "Composez #144# ou validez dans l'application Orange Money pour confirmer.",
    },
    "moov_money": {
        "label": "Moov Money",
        "couleur": "#0072CE",
        "instruction": "Vous allez recevoir une notification Moov Money. "
                       "Composez #145# ou validez dans l'application Moov Money pour confirmer.",
    },
    "wave": {
        "label": "Wave",
        "couleur": "#1DC8E0",
        "instruction": "Ouvrez votre application Wave : une demande de paiement "
                       "vient de vous être envoyée. Entrez votre code secret Wave pour confirmer.",
    },
}


def get_solde_mock(telephone=None):
    """Retourne un solde mobile money simulé."""
    return SOLDE_MOCK_DEFAUT


def simuler_debit(telephone, montant):
    """Simule un débit mobile money (utilisé pour les prélèvements quotidiens).

    Renvoie (succes: bool, message: str). Règle démo : échoue si le montant
    dépasse le solde mock, sinon succès avec une faible probabilité aléatoire
    d'échec réseau pour illustrer le parcours P04 (solde insuffisant / échec).
    """
    solde = get_solde_mock(telephone)
    if montant > solde:
        return False, "Solde mobile money insuffisant"
    if random.random() < 0.05:
        return False, "Échec réseau opérateur (simulation)"
    return True, "Débit accepté"


def simuler_confirmation_rechargement(operateur, telephone, montant, forcer_echec=False):
    """Simule la confirmation opérateur d'un rechargement (dépôt) initié par
    l'utilisateur — équivalent du push USSD/app que l'on retrouve sur les
    sites de paris sportifs (1xBet, Premier Bet, etc.) au Mali.

    Renvoie (succes: bool, message: str). Environ 8% d'échec simulé, pour
    illustrer le cas où l'utilisateur n'a pas validé à temps ou a annulé.
    `forcer_echec` permet de démontrer volontairement le parcours d'échec
    en démonstration investisseurs.
    """
    if operateur not in OPERATEURS:
        return False, "Opérateur non reconnu"
    if montant <= 0:
        return False, "Montant invalide"
    if forcer_echec or random.random() < 0.08:
        return False, "Paiement non confirmé par l'opérateur (délai dépassé ou annulé)"
    return True, "Rechargement confirmé"
