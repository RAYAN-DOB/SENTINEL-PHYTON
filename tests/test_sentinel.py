"""Tests automatisés. Lancer avec :  python -m unittest -v"""
# FONCTIONNALITÉ : prouver automatiquement que le programme marche, y compris
# dans les cas difficiles (IP fausse, fichier vide, mauvaise transition...).
# Chaque test appelle une vraie fonction du projet et vérifie son résultat.

# json : non utilisé directement, gardé pour d'éventuels tests sur les fichiers JSON
import json
# os sert à construire des chemins de fichiers
import os
# tempfile crée des dossiers temporaires (pour ne pas toucher aux vraies données)
import tempfile
# unittest = l'outil de tests de Python
import unittest
# datetime sert à fabriquer des dates d'événements
from datetime import datetime

# on importe les modules à tester
from src import incidents, inventory, logs, supervision


def echec(heure, ip="1.2.3.4", compte="root"):
    """Fabrique un événement 'échec' le 1er décembre 2026 à l'heure donnée (ex : "10:05")."""
    # un faux échec de connexion, à l'heure demandée
    return {"date": datetime.fromisoformat("2026-12-01T" + heure), "ip": ip, "compte": compte, "type": "ECHEC"}


def succes(heure, ip="1.2.3.4", compte="root"):
    # une fausse connexion réussie, à l'heure demandée
    return {"date": datetime.fromisoformat("2026-12-01T" + heure), "ip": ip, "compte": compte, "type": "SUCCES"}


# ---------- Tests de l'inventaire (partie d'Ayman) ----------
class TestInventaire(unittest.TestCase):
    def test_ip(self):
        # une IP correcte est acceptée
        self.assertTrue(inventory.ip_valide("192.168.1.10"))
        # 300 dépasse 255 : refusée
        self.assertFalse(inventory.ip_valide("300.1.1.1"))
        # seulement 3 morceaux : refusée
        self.assertFalse(inventory.ip_valide("10.0.0"))

    def test_port(self):
        # le port 22 est correct
        self.assertTrue(inventory.port_valide(22))
        # 70000 dépasse 65535 : refusé
        self.assertFalse(inventory.port_valide(70000))
        # 0 est trop petit : refusé
        self.assertFalse(inventory.port_valide(0))

    def test_doublon_et_champ_manquant(self):
        # une machine correcte
        machine = {"id": "M1", "nom": "web", "ip": "10.0.0.1", "environnement": "test", "services": []}
        # elle est acceptée (None = aucun problème)
        self.assertIsNone(inventory.verifier_machine(machine, []))
        # si l'id M1 a déjà été vu, c'est un doublon
        self.assertIn("dupliqué", inventory.verifier_machine(machine, ["M1"]))
        # une machine sans nom
        sans_nom = {"id": "M2", "ip": "10.0.0.2", "environnement": "test", "services": []}
        # elle est rejetée avec la raison « nom »
        self.assertIn("nom", inventory.verifier_machine(sans_nom, []))


# ---------- Tests de la supervision (partie d'Ayman) ----------
class TestSupervision(unittest.TestCase):
    def test_bilan_vide_sans_division_par_zero(self):
        # inventaire vide : 0 % et surtout pas de plantage (division par zéro)
        self.assertEqual(supervision.bilan([])["disponibilite"], 0)

    def test_statut_le_plus_recent_ou_error(self):
        # une machine
        machine = {"id": "M1"}
        # deux résultats pour le port 22 : UP à 9 h, DOWN à 10 h
        scenarios = [{"machine": "M1", "port": 22, "date": "2026-12-01T09:00:00", "statut": "UP"},
                     {"machine": "M1", "port": 22, "date": "2026-12-01T10:00:00", "statut": "DOWN"}]
        # le plus récent gagne : DOWN
        self.assertEqual(supervision.chercher_statut(scenarios, machine, 22), "DOWN")
        # aucun résultat pour le port 80 : ERROR
        self.assertEqual(supervision.chercher_statut(scenarios, machine, 80), "ERROR")


# ---------- Tests des journaux SSH (partie de Farhan) ----------
class TestLogs(unittest.TestCase):
    def test_deux_formats(self):
        # une ligne au format ISO
        iso = logs.lire_ligne("2026-12-01T10:00:00 srv sshd[1]: Failed password for root from 1.2.3.4 port 1 ssh2", 2026)
        # une ligne au format syslog, avec « invalid user »
        syslog = logs.lire_ligne("Dec  1 10:00:00 srv sshd[1]: Failed password for invalid user bob from 1.2.3.4 port 1 ssh2", 2026)
        # le compte est bien trouvé dans le format ISO
        self.assertEqual(iso["compte"], "root")
        # et dans le format syslog (bob, pas « invalid »)
        self.assertEqual(syslog["compte"], "bob")

    def test_format_du_prof_garde_l_heure(self):
        # une ligne du auth.log fourni sur Learn : un espace entre la date et l'heure
        evt = logs.lire_ligne("2026-11-23 09:01:12 sshd: Failed password for admin from 192.168.10.15", 2026)
        # l'heure n'est pas perdue (sinon tout tombe à 00:00 et R1 donne une fausse alerte)
        self.assertEqual(evt["date"], datetime(2026, 11, 23, 9, 1, 12))
        # le compte et l'IP sont bien trouvés
        self.assertEqual((evt["compte"], evt["ip"]), ("admin", "192.168.10.15"))

    def test_ligne_cassee_et_fichier_vide(self):
        # une ligne qui ne veut rien dire n'est pas reconnue (None)
        self.assertIsNone(logs.lire_ligne("n'importe quoi", 2026))
        # on crée un fichier de logs vide dans un dossier temporaire
        fichier = os.path.join(tempfile.mkdtemp(), "vide.log")
        open(fichier, "w").close()
        # on l'analyse
        evenements, stats = logs.analyser_fichiers([fichier], 2026)
        # aucun événement, et pas de plantage
        self.assertEqual(evenements, [])

    def test_r1_dans_la_fenetre_meme_dans_le_desordre(self):
        # 5 échecs en 4 minutes, écrits dans le désordre
        evts = [echec("10:04"), echec("10:00"), echec("10:02"), echec("10:01"), echec("10:03")]
        # R1 (5 échecs en 10 min) donne bien 1 alerte : l'ordre ne compte pas
        self.assertEqual(len(logs.regle_r1(evts, seuil=5, minutes=10)), 1)

    def test_r1_hors_fenetre_pas_d_alerte(self):
        # 5 échecs, mais espacés de 6 minutes
        evts = [echec("10:00"), echec("10:06"), echec("10:12"), echec("10:18"), echec("10:24")]
        # jamais 5 échecs dans 10 minutes : aucune alerte
        self.assertEqual(logs.regle_r1(evts, seuil=5, minutes=10), [])

    def test_r2_alerte(self):
        # 3 échecs puis une connexion réussie
        evts = [echec("10:00"), echec("10:01"), echec("10:02"), succes("10:03")]
        # R2 donne 1 alerte
        self.assertEqual(len(logs.regle_r2(evts, seuil=3, minutes=10)), 1)

    def test_r2_contre_exemple(self):
        # seulement 2 échecs avant le succès
        evts = [echec("10:00"), echec("10:01"), succes("10:02")]
        # pas assez d'échecs : aucune alerte
        self.assertEqual(logs.regle_r2(evts, seuil=3, minutes=10), [])


# ---------- Tests des incidents (partie de Dheeran) ----------
class TestIncidents(unittest.TestCase):
    def setUp(self):
        # avant CHAQUE test : des données vides...
        self.donnees = {"alertes": {}, "incidents": {}}
        # ... et une alerte de test
        alerte = {"id": "A1", "ip": "1.2.3.4", "gravite": "MOYENNE", "description": "test"}
        # on ajoute l'alerte
        incidents.ajouter_alertes(self.donnees, [alerte])

    def test_transitions(self):
        # on crée un incident (OPEN)
        inc = incidents.creer_incident(self.donnees, "A1")
        # OPEN -> RESOLVED doit être refusé (on ne saute pas d'étape)
        with self.assertRaises(ValueError):
            incidents.changer_statut(self.donnees, inc, "RESOLVED")
        # OPEN -> IN_PROGRESS est accepté
        incidents.changer_statut(self.donnees, inc, "IN_PROGRESS")
        # IN_PROGRESS -> RESOLVED est accepté
        incidents.changer_statut(self.donnees, inc, "RESOLVED")
        # l'incident est bien RESOLVED
        self.assertEqual(self.donnees["incidents"][inc]["statut"], "RESOLVED")

    def test_incident_inconnu(self):
        # changer le statut d'un incident qui n'existe pas doit être refusé
        with self.assertRaises(ValueError):
            incidents.changer_statut(self.donnees, "INC-999", "IN_PROGRESS")

    def test_pas_de_doublon(self):
        # la même alerte (même id A1) une 2e fois
        alerte = {"id": "A1", "ip": "1.2.3.4", "gravite": "MOYENNE", "description": "test"}
        # 0 nouvelle alerte : pas de doublon
        self.assertEqual(incidents.ajouter_alertes(self.donnees, [alerte]), 0)

    def test_sauvegarde_et_relecture(self):
        # on crée un incident
        inc = incidents.creer_incident(self.donnees, "A1")
        # fichier de sauvegarde dans un dossier temporaire
        fichier = os.path.join(tempfile.mkdtemp(), "incidents.json")
        # on sauvegarde
        incidents.sauvegarder(self.donnees, fichier)
        # on relit, comme un redémarrage du programme
        relu = incidents.charger(fichier)
        # l'incident est retrouvé, toujours en OPEN
        self.assertEqual(relu["incidents"][inc]["statut"], "OPEN")


# permet aussi de lancer ce fichier directement : python tests/test_sentinel.py
if __name__ == "__main__":
    unittest.main()
