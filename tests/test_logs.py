"""Tests de F3 (journaux SSH, règles R1 et R2)."""

# À QUOI SERT CE FICHIER :
# unittest est le module de tests intégré à Python (rien à installer). Chaque classe qui hérite
# de unittest.TestCase regroupe des tests, et chaque méthode qui commence par « test_ » est un test.
# Dans un test, on appelle notre code puis on vérifie le résultat avec des assertions
# (assertEqual, assertIsNone...) : si une vérification est fausse, le test est marqué en échec.
# Pour lancer tous les tests, depuis la racine du projet :
#     python -m unittest discover -s tests -v
# (discover cherche tout seul les fichiers test_*.py dans le dossier tests, -v affiche chaque test)

import tempfile  # pour créer des dossiers temporaires, supprimés automatiquement après le test
import unittest  # le module de tests de Python
from datetime import datetime  # pour fabriquer des dates d'événements
from pathlib import Path  # pour manipuler les chemins de fichiers

# Les fonctions de src/logs.py qu'on va tester
from src.logs import analyser_ligne, detecter_r1, detecter_r2, lire_journaux, statistiques


# Petite fonction d'aide : fabrique un faux échec sans devoir écrire une vraie ligne de journal
def echec(heure, ip="203.0.113.10", compte="root"):
    """Fabrique un événement d'échec à l'heure donnée (« 08:10:00 »)."""
    h, m, s = (int(x) for x in heure.split(":"))  # on découpe « 08:10:00 » en 3 nombres
    # On renvoie un événement au même format que celui produit par analyser_ligne
    return {"date": datetime(2026, 11, 30, h, m, s), "type": "ECHEC", "compte": compte, "ip": ip}


# Même chose pour une connexion réussie : on part d'un échec et on change juste le type
def succes(heure, ip="203.0.113.10", compte="root"):
    evenement = echec(heure, ip, compte)  # on fabrique l'événement de base
    evenement["type"] = "SUCCES"  # on le transforme en réussite
    return evenement  # on le renvoie


# Tests de la lecture des lignes de journaux et des statistiques
class TestLectureLignes(unittest.TestCase):

    # Cas : une ligne au format syslog et une ligne au format ISO, pour la même heure.
    # Attendu : les deux sont reconnues avec le bon type, compte, IP, et donnent la même date.
    def test_deux_formats_de_date_reconnus(self):
        syslog = analyser_ligne("Nov 30 08:10:00 srv sshd[1]: Failed password for root from 1.2.3.4 port 22 ssh2", 2026)
        iso = analyser_ligne("2026-11-30T08:10:00+01:00 srv sshd[1]: Accepted password for bob from 1.2.3.4 port 22 ssh2", 2026)
        # La ligne syslog doit donner un ECHEC sur le compte root depuis l'IP 1.2.3.4
        self.assertEqual((syslog["type"], syslog["compte"], syslog["ip"]), ("ECHEC", "root", "1.2.3.4"))
        self.assertEqual((iso["type"], iso["compte"]), ("SUCCES", "bob"))  # la ligne ISO = un SUCCES de bob
        self.assertEqual(syslog["date"], iso["date"])  # les deux formats donnent bien la même date

    # Cas : « Failed password for invalid user oracle » (compte qui n'existe pas sur le serveur).
    # Attendu : le compte retenu est « oracle » et pas le mot « invalid ».
    def test_invalid_user_garde_le_bon_compte(self):
        evt = analyser_ligne("Nov 30 08:10:00 srv sshd[1]: Failed password for invalid user oracle from 1.2.3.4 port 22 ssh2", 2026)
        self.assertEqual(evt["compte"], "oracle")  # la regex a bien sauté « invalid user »

    # Cas : 4 lignes abîmées (texte au hasard, heure impossible, IP impossible, IP manquante).
    # Attendu : aucune n'est transformée en événement, analyser_ligne renvoie None à chaque fois.
    def test_lignes_malformees_refusees(self):
        for ligne in ["n'importe quoi",
                      "Nov 30 25:99:00 srv sshd[1]: Failed password for root from 1.2.3.4 port 22",
                      "Nov 30 08:10:00 srv sshd[1]: Failed password for root from 999.1.1.1 port 22",
                      "2026-11-30T10:10:00 srv sshd[1]: Failed password for root from"]:
            # Chaque ligne doit être refusée ; si ce n'est pas le cas, le message affiche la ligne fautive
            self.assertIsNone(analyser_ligne(ligne, 2026), ligne)

    # Cas : un fichier vide, un fichier avec 1 ligne cassée + 1 ligne correcte, et un fichier absent.
    # Attendu : 1 seul événement, 1 ligne non reconnue comptée, 1 fichier introuvable, et pas de plantage.
    def test_fichier_vide_et_lignes_non_reconnues_comptees(self):
        with tempfile.TemporaryDirectory() as dossier:  # dossier temporaire pour les faux journaux
            vide = Path(dossier) / "vide.log"
            vide.write_text("", encoding="utf-8")  # fichier complètement vide
            sale = Path(dossier) / "sale.log"
            sale.write_text("ligne cassée\nNov 30 08:10:00 srv sshd[1]: Failed password for root from 1.2.3.4 port 22\n", encoding="utf-8")
            # On lit les 3 fichiers d'un coup, dont « absent.log » qui n'existe pas
            evenements, stats = lire_journaux([vide, sale, Path(dossier) / "absent.log"], 2026)
        self.assertEqual(len(evenements), 1)  # seule la bonne ligne devient un événement
        self.assertEqual(stats["lignes_non_reconnues"], 1)  # la ligne cassée est comptée, pas oubliée
        self.assertEqual(len(stats["fichiers_introuvables"]), 1)  # le fichier absent est signalé

    # Cas : 4 IP avec respectivement 3, 2, 1 et 1 échecs.
    # Attendu : le top 3 contient les IP dans l'ordre du plus grand nombre d'échecs.
    def test_top3_des_ip(self):
        evenements = [echec("08:00:00", "1.1.1.1")] * 3 + [echec("08:00:00", "2.2.2.2")] * 2 + [echec("08:00:00", "3.3.3.3")] + [echec("08:00:00", "4.4.4.4")]
        top = statistiques(evenements)["top3_ip"]  # liste de couples (ip, nombre)
        # On ne garde que les IP et on vérifie l'ordre : la 4e IP ne doit pas apparaître
        self.assertEqual([ip for ip, _ in top], ["1.1.1.1", "2.2.2.2", "3.3.3.3"])


# Tests de la règle R1 (force brute depuis une même IP)
class TestRegleR1(unittest.TestCase):
    """R1 : N échecs d'une même IP en M minutes (ici N=5, M=10)."""

    # Cas : 5 échecs de la même IP entre 08:00:00 et 08:09:59 (donc en moins de 10 minutes).
    # Attendu : exactement 1 alerte R1.
    def test_r1_declenchee_dans_la_fenetre(self):
        evenements = [echec(h) for h in ("08:00:00", "08:02:00", "08:04:00", "08:06:00", "08:09:59")]
        self.assertEqual(len(detecter_r1(evenements, 5, 10)), 1)  # seuil atteint → une seule alerte

    # Cas : 5 échecs mais trop espacés dans le temps.
    # Attendu : aucune alerte, car la fenêtre glissante n'en contient jamais 5 à la fois.
    def test_r1_pas_declenchee_hors_fenetre(self):
        # 5 échecs, mais espacés de 7 minutes : jamais 5 dans une même fenêtre de 10 min
        evenements = [echec(h) for h in ("08:00:00", "08:07:00", "08:14:00", "08:21:00", "08:28:00")]
        self.assertEqual(detecter_r1(evenements, 5, 10), [])  # liste d'alertes vide

    # Cas : les 5 échecs sont donnés dans le désordre (comme des lignes mélangées dans un fichier).
    # Attendu : l'alerte est quand même trouvée, car la règle trie d'abord par date.
    def test_r1_fonde_sur_les_dates_et_pas_sur_l_ordre_du_fichier(self):
        dans_le_desordre = [echec(h) for h in ("08:09:00", "08:00:00", "08:05:00", "08:02:00", "08:07:00")]
        self.assertEqual(len(detecter_r1(dans_le_desordre, 5, 10)), 1)  # 1 alerte malgré le désordre

    # Cas : on lance deux fois la détection sur les mêmes événements.
    # Attendu : l'alerte a le même identifiant les deux fois (c'est ce qui empêche les doublons).
    def test_r1_meme_identifiant_si_on_relance(self):
        evenements = [echec(h) for h in ("08:00:00", "08:01:00", "08:02:00", "08:03:00", "08:04:00")]
        # On compare l'id de la 1re analyse avec l'id de la 2e analyse : ils doivent être égaux
        self.assertEqual(detecter_r1(evenements, 5, 10)[0]["id"], detecter_r1(evenements, 5, 10)[0]["id"])


# Tests de la règle R2 (connexion réussie juste après plusieurs échecs)
class TestRegleR2(unittest.TestCase):
    """R2 : réussite après au moins N échecs (même compte, même IP) en M minutes (ici N=3, M=10)."""

    # Cas : 3 échecs puis une réussite, même compte, même IP, en 3 minutes.
    # Attendu : 1 alerte, et c'est bien une alerte de la règle R2.
    def test_r2_declenchee(self):
        evenements = [echec("08:00:00"), echec("08:01:00"), echec("08:02:00"), succes("08:03:00")]
        alertes = detecter_r2(evenements, 3, 10)  # seuil N=3, fenêtre M=10 minutes
        self.assertEqual(len(alertes), 1)  # une seule alerte
        self.assertEqual(alertes[0]["regle"], "R2")  # elle porte bien le nom de la règle R2

    # Contre-exemple : seulement 2 échecs avant la réussite.
    # Attendu : pas d'alerte, car le seuil de 3 échecs n'est pas atteint.
    def test_r2_contre_exemple_pas_assez_d_echecs(self):
        evenements = [echec("08:00:00"), echec("08:01:00"), succes("08:02:00")]
        self.assertEqual(detecter_r2(evenements, 3, 10), [])  # aucune alerte

    # Contre-exemple : 3 échecs sur root, mais la réussite est sur un AUTRE compte (alice).
    # Attendu : pas d'alerte, car R2 exige le même compte ET la même IP.
    def test_r2_contre_exemple_autre_compte(self):
        evenements = [echec("08:00:00"), echec("08:01:00"), echec("08:02:00"), succes("08:03:00", compte="alice")]
        self.assertEqual(detecter_r2(evenements, 3, 10), [])  # aucune alerte

    # Contre-exemple : 3 échecs à 08:00, mais la réussite n'arrive qu'à 08:30.
    # Attendu : pas d'alerte, car les échecs sont sortis de la fenêtre de 10 minutes.
    def test_r2_contre_exemple_echecs_trop_anciens(self):
        evenements = [echec("08:00:00"), echec("08:01:00"), echec("08:02:00"), succes("08:30:00")]
        self.assertEqual(detecter_r2(evenements, 3, 10), [])  # aucune alerte


# Permet aussi de lancer ce fichier seul : python -m tests.test_logs
if __name__ == "__main__":
    unittest.main()  # lance tous les tests de ce fichier
