"""Tests automatisés. Lancer avec :  python -m unittest -v"""
import json
import os
import tempfile
import unittest
from datetime import datetime

from src import incidents, inventory, logs, supervision


def echec(heure, ip="1.2.3.4", compte="root"):
    """Fabrique un événement 'échec' le 1er décembre 2026 à l'heure donnée (ex : "10:05")."""
    return {"date": datetime.fromisoformat("2026-12-01T" + heure), "ip": ip, "compte": compte, "type": "ECHEC"}


def succes(heure, ip="1.2.3.4", compte="root"):
    return {"date": datetime.fromisoformat("2026-12-01T" + heure), "ip": ip, "compte": compte, "type": "SUCCES"}


class TestInventaire(unittest.TestCase):
    def test_ip(self):
        self.assertTrue(inventory.ip_valide("192.168.1.10"))
        self.assertFalse(inventory.ip_valide("300.1.1.1"))
        self.assertFalse(inventory.ip_valide("10.0.0"))

    def test_port(self):
        self.assertTrue(inventory.port_valide(22))
        self.assertFalse(inventory.port_valide(70000))
        self.assertFalse(inventory.port_valide(0))

    def test_doublon_et_champ_manquant(self):
        machine = {"id": "M1", "nom": "web", "ip": "10.0.0.1", "environnement": "test", "services": []}
        self.assertIsNone(inventory.verifier_machine(machine, []))
        self.assertIn("dupliqué", inventory.verifier_machine(machine, ["M1"]))
        sans_nom = {"id": "M2", "ip": "10.0.0.2", "environnement": "test", "services": []}
        self.assertIn("nom", inventory.verifier_machine(sans_nom, []))


class TestSupervision(unittest.TestCase):
    def test_bilan_vide_sans_division_par_zero(self):
        self.assertEqual(supervision.bilan([])["disponibilite"], 0)

    def test_statut_le_plus_recent_ou_error(self):
        machine = {"id": "M1"}
        scenarios = [{"machine": "M1", "port": 22, "date": "2026-12-01T09:00:00", "statut": "UP"},
                     {"machine": "M1", "port": 22, "date": "2026-12-01T10:00:00", "statut": "DOWN"}]
        self.assertEqual(supervision.chercher_statut(scenarios, machine, 22), "DOWN")
        self.assertEqual(supervision.chercher_statut(scenarios, machine, 80), "ERROR")


class TestLogs(unittest.TestCase):
    def test_deux_formats(self):
        iso = logs.lire_ligne("2026-12-01T10:00:00 srv sshd[1]: Failed password for root from 1.2.3.4 port 1 ssh2", 2026)
        syslog = logs.lire_ligne("Dec  1 10:00:00 srv sshd[1]: Failed password for invalid user bob from 1.2.3.4 port 1 ssh2", 2026)
        self.assertEqual(iso["compte"], "root")
        self.assertEqual(syslog["compte"], "bob")

    def test_format_du_prof_garde_l_heure(self):
        # format du auth.log fourni sur Learn : espace entre la date et l'heure
        evt = logs.lire_ligne("2026-11-23 09:01:12 sshd: Failed password for admin from 192.168.10.15", 2026)
        self.assertEqual(evt["date"], datetime(2026, 11, 23, 9, 1, 12))   # l'heure n'est pas perdue
        self.assertEqual((evt["compte"], evt["ip"]), ("admin", "192.168.10.15"))

    def test_ligne_cassee_et_fichier_vide(self):
        self.assertIsNone(logs.lire_ligne("n'importe quoi", 2026))
        fichier = os.path.join(tempfile.mkdtemp(), "vide.log")
        open(fichier, "w").close()
        evenements, stats = logs.analyser_fichiers([fichier], 2026)
        self.assertEqual(evenements, [])

    def test_r1_dans_la_fenetre_meme_dans_le_desordre(self):
        evts = [echec("10:04"), echec("10:00"), echec("10:02"), echec("10:01"), echec("10:03")]
        self.assertEqual(len(logs.regle_r1(evts, seuil=5, minutes=10)), 1)

    def test_r1_hors_fenetre_pas_d_alerte(self):
        evts = [echec("10:00"), echec("10:06"), echec("10:12"), echec("10:18"), echec("10:24")]
        self.assertEqual(logs.regle_r1(evts, seuil=5, minutes=10), [])

    def test_r2_alerte(self):
        evts = [echec("10:00"), echec("10:01"), echec("10:02"), succes("10:03")]
        self.assertEqual(len(logs.regle_r2(evts, seuil=3, minutes=10)), 1)

    def test_r2_contre_exemple(self):
        evts = [echec("10:00"), echec("10:01"), succes("10:02")]       # seulement 2 échecs
        self.assertEqual(logs.regle_r2(evts, seuil=3, minutes=10), [])


class TestIncidents(unittest.TestCase):
    def setUp(self):
        self.donnees = {"alertes": {}, "incidents": {}}
        alerte = {"id": "A1", "ip": "1.2.3.4", "gravite": "MOYENNE", "description": "test"}
        incidents.ajouter_alertes(self.donnees, [alerte])

    def test_transitions(self):
        inc = incidents.creer_incident(self.donnees, "A1")
        with self.assertRaises(ValueError):
            incidents.changer_statut(self.donnees, inc, "RESOLVED")      # on ne saute pas d'étape
        incidents.changer_statut(self.donnees, inc, "IN_PROGRESS")
        incidents.changer_statut(self.donnees, inc, "RESOLVED")
        self.assertEqual(self.donnees["incidents"][inc]["statut"], "RESOLVED")

    def test_incident_inconnu(self):
        with self.assertRaises(ValueError):
            incidents.changer_statut(self.donnees, "INC-999", "IN_PROGRESS")

    def test_pas_de_doublon(self):
        alerte = {"id": "A1", "ip": "1.2.3.4", "gravite": "MOYENNE", "description": "test"}
        self.assertEqual(incidents.ajouter_alertes(self.donnees, [alerte]), 0)

    def test_sauvegarde_et_relecture(self):
        inc = incidents.creer_incident(self.donnees, "A1")
        fichier = os.path.join(tempfile.mkdtemp(), "incidents.json")
        incidents.sauvegarder(self.donnees, fichier)
        relu = incidents.charger(fichier)              # comme un redémarrage du programme
        self.assertEqual(relu["incidents"][inc]["statut"], "OPEN")


if __name__ == "__main__":
    unittest.main()
