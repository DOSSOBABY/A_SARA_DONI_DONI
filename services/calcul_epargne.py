"""RG-01 — Calcul d'épargne.

Montant quotidien = max(0, plafond(Objectif - Solde, 0) / jours_restants)
Les montants sont en FCFA entiers ; le reliquat est absorbé au dernier
prélèvement (cf. cahier des charges §14, RG-01).
"""
import math


def montant_quotidien(objectif_montant, solde_actuel, jours_restants):
    """Calcule le montant à prélever chaque jour, arrondi au FCFA supérieur."""
    reste = max(0, objectif_montant - solde_actuel)
    jours = max(1, jours_restants)
    return math.ceil(reste / jours)


def montant_dernier_prelevement(objectif_montant, solde_actuel):
    """Absorbe le reliquat final pour éviter les écarts de centimes."""
    return max(0, objectif_montant - solde_actuel)


def frais_abandon(montant_actuel, pourcentage=5):
    """RG-04 — frais retenus en cas d'abandon d'objectif."""
    return round(montant_actuel * pourcentage / 100)
