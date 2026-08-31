import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from services.calcul_epargne import montant_quotidien, montant_dernier_prelevement, frais_abandon


def test_montant_quotidien_basique():
    assert montant_quotidien(100000, 0, 100) == 1000


def test_montant_quotidien_arrondi():
    # 100000/30 = 3333.33 -> arrondi supérieur = 3334
    assert montant_quotidien(100000, 0, 30) == 3334


def test_montant_quotidien_objectif_deja_atteint():
    assert montant_quotidien(100000, 100000, 10) == 0


def test_montant_quotidien_objectif_depasse():
    assert montant_quotidien(100000, 120000, 10) == 0


def test_montant_dernier_prelevement_absorbe_reliquat():
    assert montant_dernier_prelevement(100000, 99700) == 300


def test_frais_abandon():
    assert frais_abandon(100000, 5) == 5000
    assert frais_abandon(0, 5) == 0


def test_montant_quotidien_jours_minimum_un():
    # jours_restants=0 doit être traité comme 1 jour minimum
    assert montant_quotidien(1000, 0, 0) == 1000
