"""Tests de F1 (inventaire). Lancer depuis la racine : python -m unittest discover -s tests -v"""

# À QUOI SERT CE FICHIER :
# unittest est le module de tests intégré à Python (rien à installer). Chaque classe qui hérite
# de unittest.TestCase regroupe des tests, et chaque méthode qui commence par « test_ » est un test.
# Dans un test, on appelle notre code puis on vérifie le résultat avec des assertions
# (assertEqual, assertIn, assertRaises...) : si une vérification est fausse, le test échoue.
# Pour lancer tous les tests, depuis la racine du projet :
#     python -m unittest discover -s tests -v
# (discover cherche tout seul les fichiers test_*.py dans le dossier tests, -v affiche chaque test)

import json  # module JSON (importé mais pas utilisé dans ces tests ; il ne gêne pas)
import tempfile  # pour créer des dossiers temporaires, supprimés automatiquement après le test
import unittest  # le module de tests de Python
from pathlib import Path  # pour manipuler les chemins de fichiers

# Les fonctions de src/inventory.py qu'on va tester
from src.inventory import charger_inventaire, filtrer_par_environnement, valider_inventaire
from src.outils import ErreurDonnees  # notre erreur maison pour les fichiers absents ou cassés


# Fonction d'aide : chaque paramètre a une valeur correcte par défaut, on change juste celui à tester
def machine(ident="M1", ip="192.168.1.1", port=22, environnement="production"):
    """Fabrique une machine correcte qu'on peut ensuite abîmer dans un test."""
    # Une machine avec un seul service SSH (nom, port, délai de réponse en secondes)
    return {"id": ident, "nom": "serveur", "ip": ip, "environnement": environnement,
            "services": [{"nom": "ssh", "port": port, "delai": 3}]}  # liste des services de la machine


# Tests de la validation et du chargement de l'inventaire
class TestInventaire(unittest.TestCase):

    # Cas : une machine entièrement correcte.
    # Attendu : elle est acceptée et il n'y a aucune anomalie.
    def test_machine_correcte_acceptee(self):
        machines, anomalies = valider_inventaire([machine()])
        self.assertEqual(len(machines), 1)  # la machine est gardée
        self.assertEqual(anomalies, [])  # aucune anomalie signalée

    # Cas : une IP impossible (300 dépasse 255).
    # Attendu : la machine est rejetée avec le message « adresse IPv4 invalide ».
    def test_ip_invalide_rejetee(self):
        machines, anomalies = valider_inventaire([machine(ip="192.168.1.300")])
        self.assertEqual(machines, [])  # aucune machine gardée
        self.assertIn("adresse IPv4 invalide", anomalies[0]["erreurs"][0])  # le message explique pourquoi

    # Cas : un port à 70000 (un port valide va de 1 à 65535).
    # Attendu : la machine est rejetée avec le message « port invalide ».
    def test_port_70000_rejete(self):
        machines, anomalies = valider_inventaire([machine(port=70000)])
        self.assertEqual(machines, [])  # aucune machine gardée
        self.assertIn("port invalide", anomalies[0]["erreurs"][0])  # le message parle bien du port

    # Cas : deux machines ont le même identifiant « A », suivies d'une machine « B » correcte.
    # Attendu : le doublon est rejeté, mais la lecture continue et B est bien gardée.
    def test_identifiant_duplique_rejete_sans_arreter_le_reste(self):
        donnees = [machine("A"), machine("A", ip="10.0.0.2"), machine("B")]
        machines, anomalies = valider_inventaire(donnees)
        self.assertEqual([m["id"] for m in machines], ["A", "B"])   # B est bien traitée après l'erreur
        self.assertIn("dupliqué", anomalies[0]["erreurs"][0])  # le 2e « A » est signalé comme doublon

    # Cas : une machine à laquelle on a retiré le champ « ip ».
    # Attendu : l'anomalie indique précisément le champ qui manque.
    def test_champ_manquant_signale(self):
        incomplete = machine()
        del incomplete["ip"]  # on supprime volontairement le champ ip
        _, anomalies = valider_inventaire([incomplete])  # « _ » : on ignore la liste des machines
        self.assertEqual(anomalies[0]["erreurs"], ["champ manquant : ip"])  # message exact attendu

    # Cas : un inventaire sans aucune machine.
    # Attendu : pas de plantage, deux listes vides (machines et anomalies).
    def test_inventaire_vide(self):
        self.assertEqual(valider_inventaire([]), ([], []))  # rien à garder, rien à signaler

    # Cas : une machine en production et une en test.
    # Attendu : le filtre « test » ne garde que T, et sans filtre (None) on garde les deux.
    def test_filtrer_par_environnement(self):
        machines, _ = valider_inventaire([machine("P"), machine("T", environnement="test")])
        self.assertEqual([m["id"] for m in filtrer_par_environnement(machines, "test")], ["T"])  # seule T
        self.assertEqual(len(filtrer_par_environnement(machines, None)), 2)  # pas de filtre → les 2

    # Cas : un fichier qui n'existe pas, puis un fichier JSON mal écrit.
    # Attendu : dans les deux cas une ErreurDonnees claire, et pas un plantage Python.
    def test_fichier_introuvable_et_json_invalide(self):
        with self.assertRaises(ErreurDonnees):  # fichier absent → ErreurDonnees
            charger_inventaire("fichier_qui_nexiste_pas.json")
        with tempfile.TemporaryDirectory() as dossier:
            casse = Path(dossier) / "casse.json"
            casse.write_text("[{ pas du json", encoding="utf-8")  # JSON volontairement cassé
            with self.assertRaises(ErreurDonnees):  # JSON invalide → ErreurDonnees
                charger_inventaire(casse)

    # Cas : un inventaire au format CSV (séparateur « ; »), où les services sont écrits
    # « nom:port:délai » et séparés par « | ».
    # Attendu : M1 est lue avec ses 2 services, et M2 (port « abc ») part dans les anomalies.
    def test_lecture_csv(self):
        with tempfile.TemporaryDirectory() as dossier:
            fichier = Path(dossier) / "inv.csv"
            fichier.write_text("id;nom;ip;environnement;services\n"  # ligne d'en-tête
                               "M1;srv;10.0.0.1;test;ssh:22:3|http:80:2\n"  # machine correcte, 2 services
                               "M2;srv;10.0.0.2;test;ssh:abc:3\n", encoding="utf-8")  # port non numérique
            machines, anomalies = charger_inventaire(fichier)
        self.assertEqual(len(machines[0]["services"]), 2)  # M1 a bien ses 2 services (ssh et http)
        self.assertEqual(anomalies[0]["id"], "M2")  # c'est M2 qui est signalée en anomalie


# Permet aussi de lancer ce fichier seul : python -m tests.test_inventaire
if __name__ == "__main__":
    unittest.main()  # lance tous les tests de ce fichier
