"""Tests de F4 (incidents) et F5 (sauvegarde, rapports, absence de doublons)."""

# À QUOI SERT CE FICHIER :
# unittest est le module de tests intégré à Python (rien à installer). Chaque classe qui hérite
# de unittest.TestCase regroupe des tests, et chaque méthode qui commence par « test_ » est un test.
# Dans un test, on appelle notre code puis on vérifie le résultat avec des assertions
# (assertEqual, assertRaises...) : si une vérification est fausse, le test est marqué en échec.
# Pour lancer tous les tests, depuis la racine du projet :
#     python -m unittest discover -s tests -v
# (discover cherche tout seul les fichiers test_*.py dans le dossier tests, -v affiche chaque test)

import csv  # pour relire le fichier CSV produit par l'export
import json  # pour écrire une fausse config et relire le rapport JSON
import tempfile  # pour créer des dossiers temporaires, supprimés automatiquement après le test
import unittest  # le module de tests de Python
from pathlib import Path  # pour manipuler les chemins de fichiers

from src import incidents  # le module testé : gestion des alertes et des incidents
from src.outils import ErreurDonnees, ErreurMetier, charger_config  # nos erreurs maison et la lecture de config
from src.rapports import exporter_alertes_incidents_json, exporter_supervision_csv  # les fonctions d'export

# Une fausse alerte R1, au même format que celles produites par src/logs.py
ALERTE = {"id": "R1-test", "regle": "R1", "date": "2026-11-30T08:10:00", "ip": "203.0.113.10",
          "compte": "root", "gravite": "MOYENNE", "description": "test"}  # suite de l'alerte


# Fonction d'aide : prépare une base neuve qui contient déjà notre alerte de test
def base_avec_une_alerte():
    base = incidents.base_vide()  # base vide : aucune alerte, aucun incident
    incidents.ajouter_alertes(base, [ALERTE])  # on y ajoute la fausse alerte
    return base  # chaque test repart ainsi d'une base propre


# Tests du cycle de vie des incidents et de leur sauvegarde
class TestIncidents(unittest.TestCase):

    # Cas : on crée un incident puis on le fait passer OPEN → IN_PROGRESS → RESOLVED.
    # Attendu : il démarre en OPEN, finit en RESOLVED, et l'historique garde les 3 étapes.
    def test_cycle_complet_open_in_progress_resolved(self):
        base = base_avec_une_alerte()
        incident = incidents.creer_incident(base, "R1-test")  # incident créé à partir de l'alerte
        self.assertEqual(incident["statut"], "OPEN")  # un nouvel incident est toujours OPEN
        incidents.changer_statut(base, incident["id"], "IN_PROGRESS")
        incidents.changer_statut(base, incident["id"], "RESOLVED")
        self.assertEqual(incident["statut"], "RESOLVED")  # les deux passages ont bien été appliqués
        self.assertEqual(len(incident["historique"]), 3)  # création + 2 changements = 3 étapes

    # Cas : on essaie des passages interdits (sauter une étape, revenir en arrière).
    # Attendu : une ErreurMetier est levée à chaque fois.
    def test_transitions_interdites(self):
        base = base_avec_une_alerte()
        incident = incidents.creer_incident(base, "R1-test")
        with self.assertRaises(ErreurMetier):          # on ne saute pas IN_PROGRESS
            incidents.changer_statut(base, incident["id"], "RESOLVED")
        incidents.changer_statut(base, incident["id"], "IN_PROGRESS")  # passage autorisé
        with self.assertRaises(ErreurMetier):          # pas de retour en arrière
            incidents.changer_statut(base, incident["id"], "OPEN")

    # Cas : on utilise un numéro d'incident et un identifiant d'alerte qui n'existent pas.
    # Attendu : une ErreurMetier à chaque fois, et aucun incident n'est créé par erreur.
    def test_identifiants_inconnus_refuses_sans_creation(self):
        base = base_avec_une_alerte()
        with self.assertRaises(ErreurMetier):  # l'incident INC-9999 n'existe pas → refus
            incidents.changer_statut(base, "INC-9999", "IN_PROGRESS")
        with self.assertRaises(ErreurMetier):  # l'alerte « R1-nexiste-pas » n'existe pas → refus
            incidents.creer_incident(base, "R1-nexiste-pas")
        self.assertEqual(base["incidents"], {})  # la base ne contient toujours aucun incident

    # Cas : on ajoute deux fois la même alerte, et on veut 2 incidents pour la même alerte.
    # Attendu : 0 nouvelle alerte la 2e fois, 2e incident refusé, et plus rien à convertir.
    def test_pas_de_doublon(self):
        base = base_avec_une_alerte()
        self.assertEqual(incidents.ajouter_alertes(base, [ALERTE]), 0)   # même alerte une 2e fois
        incidents.creer_incident(base, "R1-test")  # premier incident : accepté
        with self.assertRaises(ErreurMetier):                             # 2e incident pour la même alerte
            incidents.creer_incident(base, "R1-test")
        # Toutes les alertes ont déjà leur incident : la conversion en masse ne crée rien
        self.assertEqual(incidents.convertir_toutes_les_alertes(base), [])

    # Cas : on sauvegarde la base dans un fichier JSON puis on la recharge (comme un redémarrage).
    # Attendu : pas d'avertissement, et l'incident est retrouvé avec son statut et son historique.
    def test_persistance_entre_deux_executions(self):
        with tempfile.TemporaryDirectory() as dossier:  # dossier temporaire pour le fichier JSON
            fichier = Path(dossier) / "incidents.json"
            base = base_avec_une_alerte()
            incident = incidents.creer_incident(base, "R1-test")
            incidents.changer_statut(base, incident["id"], "IN_PROGRESS")
            incidents.sauvegarder_base(base, fichier)  # écriture sur le disque

            rechargee, avertissement = incidents.charger_base(fichier)     # « redémarrage »
        self.assertIsNone(avertissement)  # le fichier était correct : aucun avertissement
        self.assertEqual(rechargee["incidents"]["INC-0001"]["statut"], "IN_PROGRESS")  # statut conservé
        self.assertEqual(len(rechargee["incidents"]["INC-0001"]["historique"]), 2)  # historique conservé

    # Cas : le fichier incidents.json est abîmé (JSON invalide).
    # Attendu : pas de plantage, base vide, un avertissement, et une copie de sécurité du fichier.
    def test_fichier_incidents_abime_copie_de_securite(self):
        with tempfile.TemporaryDirectory() as dossier:
            fichier = Path(dossier) / "incidents.json"
            fichier.write_text("{ abîmé", encoding="utf-8")  # on écrit volontairement du JSON cassé
            base, avertissement = incidents.charger_base(fichier)
            copies = list(Path(dossier).glob("incidents.json.corrompu-*"))  # on cherche la copie de secours
        self.assertEqual(base["incidents"], {})  # on repart d'une base vide
        self.assertIsNotNone(avertissement)  # l'utilisateur est prévenu du problème
        self.assertEqual(len(copies), 1)  # l'ancien fichier a été mis de côté (pas perdu)


# Tests des exports (F5) et de la lecture de la configuration
class TestRapportsEtConfig(unittest.TestCase):

    # Cas : on exporte un résultat de supervision en CSV et les alertes/incidents en JSON.
    # Attendu : on peut relire les deux fichiers et ils contiennent les bonnes valeurs.
    def test_exports_csv_et_json(self):
        supervision = {"lignes": [{"machine": "M1", "nom": "srv", "ip": "10.0.0.1", "environnement": "test",
                                   "service": "ssh", "port": 22, "statut": "UP", "date_resultat": "", "message": ""}]}
        base = base_avec_une_alerte()
        with tempfile.TemporaryDirectory() as dossier:
            chemin_csv = exporter_supervision_csv(supervision, Path(dossier) / "s.csv")  # export CSV
            chemin_json = exporter_alertes_incidents_json(base, Path(dossier) / "a.json")  # export JSON
            # utf-8-sig : le CSV commence par un BOM (pour Excel), on le relit en l'ignorant
            with open(chemin_csv, encoding="utf-8-sig") as f:
                lignes = list(csv.DictReader(f, delimiter=";"))  # chaque ligne devient un dictionnaire
            rapport = json.loads(chemin_json.read_text(encoding="utf-8"))  # on relit le rapport JSON
        self.assertEqual(lignes[0]["statut"], "UP")  # la ligne du CSV a gardé le bon statut
        self.assertEqual(rapport["nb_alertes"], 1)  # le rapport JSON compte bien 1 alerte

    # Cas : une config avec un seuil R1 correct (3), puis avec un seuil impossible (0).
    # Attendu : le 3 est bien lu, et le 0 est refusé avec une ErreurDonnees.
    def test_seuil_lu_dans_la_config_et_valeur_invalide_refusee(self):
        with tempfile.TemporaryDirectory() as dossier:
            config = Path(dossier) / "config.json"
            config.write_text(json.dumps({"regles": {"R1": {"nb_echecs": 3}}}), encoding="utf-8")
            self.assertEqual(charger_config(config)["regles"]["R1"]["nb_echecs"], 3)  # seuil lu dans le fichier
            config.write_text(json.dumps({"regles": {"R1": {"nb_echecs": 0}}}), encoding="utf-8")
            with self.assertRaises(ErreurDonnees):  # 0 échec n'a pas de sens → la config est refusée
                charger_config(config)


# Permet aussi de lancer ce fichier seul : python -m tests.test_incidents
if __name__ == "__main__":
    unittest.main()  # lance tous les tests de ce fichier
