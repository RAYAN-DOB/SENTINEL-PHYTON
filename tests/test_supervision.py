"""Tests de F2 (supervision simulée)."""

# À QUOI SERT CE FICHIER :
# unittest est le module de tests intégré à Python (rien à installer). Chaque classe qui hérite
# de unittest.TestCase regroupe des tests, et chaque méthode qui commence par « test_ » est un test.
# Dans un test, on appelle notre code puis on vérifie le résultat avec des assertions
# (assertEqual...) : si une vérification est fausse, le test est marqué en échec.
# Pour lancer tous les tests, depuis la racine du projet :
#     python -m unittest discover -s tests -v
# (discover cherche tout seul les fichiers test_*.py dans le dossier tests, -v affiche chaque test)

import unittest  # le module de tests de Python

from src.supervision import pourcentage, superviser  # les fonctions de src/supervision.py à tester

# Un petit inventaire de test : une seule machine M1 avec 2 services (ssh sur 22 et http sur 80)
MACHINES = [{"id": "M1", "nom": "srv", "ip": "10.0.0.1", "environnement": "test",
             "services": [{"nom": "ssh", "port": 22, "delai": 3}, {"nom": "http", "port": 80, "delai": 2}]}]


# Tests du bilan de supervision
class TestSupervision(unittest.TestCase):

    # Cas : ssh est UP et http est DOWN sur la machine M1.
    # Attendu : 1 UP pour M1, 1 DOWN au total, et une disponibilité de 50 %.
    def test_bilan_par_machine_et_global(self):
        resultats = [
            {"date": "2026-11-30T09:00:00", "machine": "M1", "port": 22, "statut": "UP", "message": ""},  # ssh OK
            {"date": "2026-11-30T09:00:00", "machine": "M1", "port": 80, "statut": "DOWN", "message": ""},  # http
        ]
        bilan = superviser(MACHINES, resultats)
        self.assertEqual(bilan["par_machine"]["M1"]["UP"], 1)  # bilan de la machine : 1 service UP
        self.assertEqual(bilan["global"]["DOWN"], 1)  # bilan global : 1 service DOWN
        self.assertEqual(bilan["global"]["disponibilite"], 50.0)  # 1 UP sur 2 services = 50 %

    # Cas : deux résultats pour le même service (port 80), le plus récent (09:05) est UP.
    # Attendu : c'est le résultat le plus récent qui compte, même s'il est écrit en premier.
    def test_le_resultat_le_plus_recent_gagne(self):
        resultats = [
            {"date": "2026-11-30T09:05:00", "machine": "M1", "port": 80, "statut": "UP", "message": ""},  # récent
            {"date": "2026-11-30T09:00:00", "machine": "M1", "port": 80, "statut": "DOWN", "message": ""},  # vieux
        ]
        lignes = superviser(MACHINES, resultats)["lignes"]
        # On ne garde que les lignes du port 80 : il doit y en avoir une seule, avec le statut UP
        self.assertEqual([l["statut"] for l in lignes if l["port"] == 80], ["UP"])

    # Cas : aucun résultat de supervision n'est fourni.
    # Attendu : les 2 services de M1 sont mis en ERROR (on ne sait pas s'ils marchent).
    def test_service_sans_resultat_passe_en_error(self):
        bilan = superviser(MACHINES, [])
        self.assertEqual(bilan["global"]["ERROR"], 2)  # les 2 services sont comptés en ERROR

    # Cas : inventaire vide et aucun résultat.
    # Attendu : total à 0 et disponibilité à 0 %, sans planter sur une division par zéro.
    def test_inventaire_vide_sans_division_par_zero(self):
        bilan = superviser([], [])
        self.assertEqual(bilan["global"]["total"], 0)  # aucun service à superviser
        self.assertEqual(bilan["global"]["disponibilite"], 0.0)  # pas d'erreur, juste 0 %
        self.assertEqual(pourcentage(3, 0), 0.0)  # pourcentage protège bien contre la division par 0


# Permet aussi de lancer ce fichier seul : python -m tests.test_supervision
if __name__ == "__main__":
    unittest.main()  # lance tous les tests de ce fichier
