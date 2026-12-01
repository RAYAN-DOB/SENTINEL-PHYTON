"""
logs.py — F3 : analyse des journaux SSH et détection (règles R1 et R2).

Étapes :
1. lire_journaux()   : lit un ou plusieurs fichiers, reconnaît les lignes
                       de connexion RÉUSSIE ou ÉCHOUÉE, compte les autres ;
2. statistiques()    : échecs par IP, par compte, top 3 des IP ;
3. detecter_r1()     : N échecs d'une même IP en M minutes ;
4. detecter_r2()     : connexion réussie après au moins N échecs
                       (même compte + même IP) dans les M minutes.

Deux formats de date sont reconnus en début de ligne :
- format syslog : « Nov 30 10:01:02 srv sshd[123]: ... » (pas d'année : prise dans config.json)
- format ISO    : « 2026-11-30T10:01:02+01:00 srv sshd[123]: ... »

Lignes reconnues comme événements :
- « Failed password for root from 1.2.3.4 ... »                → ECHEC
- « Failed password for invalid user bob from 1.2.3.4 ... »    → ECHEC
- « Failed publickey for root from 1.2.3.4 ... »               → ECHEC
- « Accepted password|publickey for alice from 1.2.3.4 ... »   → SUCCES
Toutes les autres lignes sont COMPTÉES comme non reconnues (jamais supprimées en silence).
"""

# COMMENT LIRE CE FICHIER :
# 1) On lit les fichiers de journaux SSH ligne par ligne et on transforme chaque ligne utile
#    en « événement » (date, ECHEC ou SUCCES, compte, IP). Les lignes inutiles sont comptées.
# 2) On trie les événements par date, puis on calcule des statistiques (échecs par IP, par compte).
# 3) On applique deux règles de détection : R1 (trop d'échecs d'une même IP en peu de temps)
#    et R2 (une connexion qui RÉUSSIT juste après plusieurs échecs : mot de passe peut-être deviné).
# 4) Chaque alerte reçoit un identifiant calculé, toujours le même, pour éviter les doublons.

import hashlib  # pour calculer une empreinte (SHA-1) qui sert d'identifiant d'alerte
import re  # module des expressions régulières : sert à reconnaître le format des lignes
from collections import Counter, defaultdict  # Counter compte, defaultdict crée les listes seul
from datetime import datetime, timedelta  # datetime = une date précise, timedelta = une durée (ex : 10 min)
from pathlib import Path  # Path permet de manipuler les chemins de fichiers proprement

from .outils import date_en_texte, ip_valide  # nos fonctions communes : date → texte, et test d'une IPv4

# Les journaux syslog écrivent le mois en anglais abrégé : ce dictionnaire donne son numéro
MOIS = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}  # suite du dictionnaire (juillet à déc.)

# Début de ligne au format syslog : « Nov 30 10:01:02 reste... »
# Détail de l'expression régulière, morceau par morceau :
#   ^                              → on commence au tout début de la ligne
#   (?P<mois>[A-Z][a-z]{2})        → groupe « mois » : une majuscule puis 2 minuscules (ex : Nov)
#   \s+                            → un ou plusieurs espaces
#   (?P<jour>\d{1,2})              → groupe « jour » : 1 ou 2 chiffres (ex : 3 ou 30)
#   \s+                            → des espaces
#   (?P<heure>\d{2}:\d{2}:\d{2})   → groupe « heure » : HH:MM:SS (ex : 10:01:02)
#   \s+                            → des espaces
#   (?P<reste>.*)$                 → groupe « reste » : tout le reste de la ligne jusqu'à la fin
RE_DATE_SYSLOG = re.compile(r"^(?P<mois>[A-Z][a-z]{2})\s+(?P<jour>\d{1,2})\s+(?P<heure>\d{2}:\d{2}:\d{2})\s+(?P<reste>.*)$")
# Début de ligne au format ISO : « 2026-11-30T10:01:02(+01:00) reste... »
# Détail de l'expression régulière :
#   ^(?P<date>\d{4}-\d{2}-\d{2}    → groupe « date » : AAAA-MM-JJ (ex : 2026-11-30)...
#   [T ]\d{2}:\d{2}:\d{2})         → ...puis un « T » ou un espace, puis HH:MM:SS (fin du groupe)
#   (?:\.\d+)?                     → facultatif : des fractions de seconde (ex : .123), non gardées
#   (?:Z|[+-]\d{2}:?\d{2})?        → facultatif : le fuseau horaire (Z ou +01:00 ou -0500), non gardé
#   \s+(?P<reste>.*)$              → des espaces puis le groupe « reste » : la fin de la ligne
RE_DATE_ISO = re.compile(r"^(?P<date>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2})(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?\s+(?P<reste>.*)$")

# Le cœur de la ligne
# Ligne d'ÉCHEC, morceau par morceau :
#   Failed                         → le texte exact « Failed »
#   (?:password|publickey)         → soit « password », soit « publickey » (groupe non capturé)
#   for (?:invalid user )?         → « for », éventuellement suivi de « invalid user » (compte inexistant)
#   (?P<compte>\S+)                → groupe « compte » : le nom du compte (tout sauf un espace)
#   from (?P<ip>\S+)               → « from » puis le groupe « ip » : l'adresse de l'attaquant
RE_ECHEC = re.compile(r"Failed (?:password|publickey) for (?:invalid user )?(?P<compte>\S+) from (?P<ip>\S+)")
# Ligne de SUCCÈS : même principe, « Accepted password/publickey for <compte> from <ip> »
# (ici pas de « invalid user » : on ne peut pas réussir avec un compte qui n'existe pas)
RE_SUCCES = re.compile(r"Accepted (?:password|publickey) for (?P<compte>\S+) from (?P<ip>\S+)")


# ---------------------------------------------------------------------------
# 1. Lecture des lignes
# ---------------------------------------------------------------------------

# Reçoit une ligne et l'année à utiliser (le format syslog ne donne pas l'année)
def lire_date_ligne(ligne, annee):
    """Lit la date au début de la ligne.

    Renvoie (date, reste_de_la_ligne) ou (None, None) si la date est absente ou fausse.
    """
    # On essaie d'abord le format ISO (2026-11-30T10:01:02)
    morceaux = RE_DATE_ISO.match(ligne)
    if morceaux:  # la ligne commence bien par une date ISO
        try:
            # fromisoformat veut un « T » entre date et heure : on remplace l'espace éventuel
            date = datetime.fromisoformat(morceaux["date"].replace(" ", "T"))
        except ValueError:  # la forme est bonne mais la date est impossible (ex : mois 13)
            return None, None  # on signale « pas de date valable »
        return date, morceaux["reste"]  # on renvoie la date et la suite de la ligne

    # Sinon on essaie le format syslog (Nov 30 10:01:02)
    morceaux = RE_DATE_SYSLOG.match(ligne)
    if morceaux and morceaux["mois"] in MOIS:  # forme reconnue ET mois existant (pas « Xyz »)
        # On découpe « 10:01:02 » sur les « : » et on convertit chaque morceau en nombre
        heure, minute, seconde = (int(x) for x in morceaux["heure"].split(":"))
        try:
            # On construit la date complète ; l'année vient du paramètre (config.json)
            date = datetime(annee, MOIS[morceaux["mois"]], int(morceaux["jour"]), heure, minute, seconde)
        except ValueError:          # ex : 25:99:00 ou 31 février
            return None, None  # date impossible → la ligne sera comptée comme non reconnue
        return date, morceaux["reste"]  # date correcte : on renvoie la date et la suite de la ligne

    return None, None  # aucun des deux formats ne correspond


# Transforme UNE ligne de texte en dictionnaire d'événement (ou None si inutilisable)
def analyser_ligne(ligne, annee):
    """Transforme une ligne de journal en événement, ou renvoie None.

    Un événement est un dictionnaire : {date, type (ECHEC/SUCCES), compte, ip}.
    """
    ligne = ligne.strip()  # on enlève les espaces et le retour à la ligne aux deux bouts
    date, reste = lire_date_ligne(ligne, annee)  # on sépare la date du reste de la ligne
    if date is None:  # pas de date valable : on ne peut pas placer l'événement dans le temps
        return None

    # On teste d'abord le motif d'échec, puis celui de succès, avec la même boucle
    for type_evenement, motif in (("ECHEC", RE_ECHEC), ("SUCCES", RE_SUCCES)):
        trouve = motif.search(reste)  # search cherche le motif n'importe où dans le reste de la ligne
        if trouve:  # le motif est présent dans la ligne
            if not ip_valide(trouve["ip"]):  # on vérifie que l'IP capturée est une vraie IPv4
                return None         # IP impossible (ex : 999.1.1.1) → ligne malformée
            # Tout est bon : on fabrique l'événement avec la date, le type, le compte et l'IP
            return {"date": date, "type": type_evenement, "compte": trouve["compte"], "ip": trouve["ip"]}
    return None  # ligne datée mais qui ne parle ni d'échec ni de succès SSH (ex : déconnexion)


# Fonction principale de lecture : reçoit une liste de chemins de fichiers et l'année
def lire_journaux(chemins, annee):
    """Lit un ou plusieurs fichiers de journaux.

    Renvoie (evenements, stats) :
    - evenements : triés par date (et non dans l'ordre du fichier) ;
    - stats : nombre de lignes lues, reconnues, non reconnues, vides,
              fichiers introuvables, exemples de lignes non reconnues.
    Un fichier introuvable n'arrête pas la lecture des autres.
    Un même fichier donné deux fois n'est lu qu'une seule fois.
    """
    evenements = []  # ici on accumule tous les événements reconnus, tous fichiers confondus
    # Compteurs de lecture : rien n'est jeté en silence, tout est compté et affichable
    stats = {
        "fichiers_lus": [],  # fichiers effectivement lus
        "fichiers_introuvables": [],  # fichiers absents (on continue quand même avec les autres)
        "lignes_total": 0,  # nombre total de lignes lues
        "lignes_vides": 0,  # lignes vides (ignorées mais comptées)
        "lignes_reconnues": 0,  # lignes transformées en événement
        "lignes_non_reconnues": 0,  # lignes qu'on n'a pas su lire (comptées, pas supprimées en douce)
        "exemples_non_reconnues": [],  # quelques exemples pour que l'utilisateur voie le problème
    }
    deja_lus = set()  # ensemble des fichiers déjà lus, pour ne pas lire deux fois le même

    for chemin in chemins:  # on traite les fichiers un par un
        chemin = Path(chemin)  # on transforme le texte en objet Path, plus pratique
        if not chemin.is_file():  # le fichier n'existe pas (ou c'est un dossier)
            stats["fichiers_introuvables"].append(str(chemin))  # on le note
            continue  # et on passe au fichier suivant sans planter
        identite = chemin.resolve()  # chemin absolu complet : « a.log » et « ./a.log » deviennent pareils
        if identite in deja_lus:  # ce fichier a déjà été lu (donné deux fois)
            continue  # on l'ignore pour ne pas compter les événements en double
        deja_lus.add(identite)  # on retient qu'il est lu

        # errors="replace" : un caractère illisible est remplacé au lieu de faire planter la lecture
        with open(chemin, encoding="utf-8", errors="replace") as fichier:
            # enumerate donne le numéro de ligne (à partir de 1) en plus de la ligne elle-même
            for numero, ligne in enumerate(fichier, start=1):
                stats["lignes_total"] += 1  # on compte toutes les lignes
                if not ligne.strip():  # ligne vide (ou seulement des espaces)
                    stats["lignes_vides"] += 1  # on la compte à part
                    continue  # et on passe à la suivante
                evenement = analyser_ligne(ligne, annee)  # on essaie de la transformer en événement
                if evenement is None:  # ligne non reconnue
                    stats["lignes_non_reconnues"] += 1  # on la compte au lieu de l'oublier
                    if len(stats["exemples_non_reconnues"]) < 5:  # on garde au maximum 5 exemples
                        # Exemple au format « fichier:numéro → début de la ligne (80 caractères max) »
                        stats["exemples_non_reconnues"].append(f"{chemin.name}:{numero} → {ligne.strip()[:80]}")
                else:  # ligne reconnue
                    evenement["source"] = f"{chemin.name}:{numero}"  # on note d'où vient l'événement
                    evenements.append(evenement)  # on l'ajoute à la liste
                    stats["lignes_reconnues"] += 1  # et on le compte
        stats["fichiers_lus"].append(str(chemin))  # fichier terminé : on l'ajoute aux fichiers lus

    # Tri par date : le tri de Python est « stable », donc deux événements
    # à la même seconde gardent l'ordre du fichier.
    # Pourquoi trier ? L'ordre des lignes dans le fichier n'est pas garanti (plusieurs fichiers,
    # journaux mélangés...) alors que les règles R1 et R2 raisonnent dans l'ordre du temps.
    evenements.sort(key=lambda e: e["date"])  # la clé de tri est la date de chaque événement
    return evenements, stats  # on renvoie les événements triés et les compteurs


# ---------------------------------------------------------------------------
# 2. Statistiques
# ---------------------------------------------------------------------------

# Calcule les chiffres affichés à l'utilisateur à partir de la liste d'événements
def statistiques(evenements):
    """Compte les échecs par IP et par compte, et donne le top 3 des IP."""
    echecs = [e for e in evenements if e["type"] == "ECHEC"]  # on ne garde que les échecs
    par_ip = Counter(e["ip"] for e in echecs)  # Counter compte combien d'échecs pour chaque IP
    par_compte = Counter(e["compte"] for e in echecs)  # même chose pour chaque compte visé
    return {
        "nb_echecs": len(echecs),  # nombre total d'échecs
        "nb_succes": sum(1 for e in evenements if e["type"] == "SUCCES"),  # on ajoute 1 par succès
        "echecs_par_ip": dict(par_ip.most_common()),  # échecs par IP, du plus grand au plus petit
        "echecs_par_compte": dict(par_compte.most_common()),  # échecs par compte, triés pareil
        "top3_ip": par_ip.most_common(3),  # les 3 IP qui ont fait le plus d'échecs
    }


# ---------------------------------------------------------------------------
# 3. Alertes
# ---------------------------------------------------------------------------

# *elements = on peut passer autant de valeurs qu'on veut (règle, IP, date...)
def identifiant_alerte(*elements):
    """Fabrique un identifiant d'alerte TOUJOURS identique pour les mêmes événements.

    Exemple : R1 + 203.0.113.10 + 2026-11-30T08:10:00 → « R1-3f9a0c2b1d ».
    C'est ce qui évite les doublons : si on relance l'analyse sur les mêmes
    journaux, on retrouve exactement les mêmes identifiants, et incidents.py
    ignore les alertes déjà connues.
    """
    texte = "|".join(str(e) for e in elements)  # on colle les valeurs avec des « | » : « R1|IP|date »
    # SHA-1 donne toujours la même empreinte pour le même texte ; on garde les 10 premiers caractères
    empreinte = hashlib.sha1(texte.encode("utf-8")).hexdigest()[:10]
    return f"{elements[0]}-{empreinte}"  # identifiant final : nom de la règle + empreinte (ex : R1-3f9a...)


# R1 = attaque par force brute : beaucoup d'échecs depuis la même IP en peu de temps
def detecter_r1(evenements, nb_echecs, fenetre_minutes, gravite="MOYENNE"):
    """R1 : au moins N échecs d'une même IP en M minutes.

    Méthode (« fenêtre glissante ») :
    - on parcourt les échecs dans l'ordre chronologique ;
    - pour chaque IP, on garde la liste de ses échecs récents ;
    - on retire de la liste ceux qui ont plus de M minutes d'écart avec le dernier ;
    - si la liste atteint N échecs → alerte, puis on vide la liste
      (il faudra N NOUVEAUX échecs pour une nouvelle alerte).
    """
    fenetre = timedelta(minutes=fenetre_minutes)  # la durée M de la fenêtre (ex : 10 minutes)
    echecs_recents = defaultdict(list)  # pour chaque IP, la liste de ses échecs encore dans la fenêtre
    alertes = []  # liste des alertes R1 trouvées

    # On re-trie par date par sécurité : la fonction reste juste même si on lui donne une liste en désordre
    for evenement in sorted(evenements, key=lambda e: e["date"]):
        if evenement["type"] != "ECHEC":  # R1 ne s'intéresse qu'aux échecs
            continue  # on saute les succès
        liste = echecs_recents[evenement["ip"]]  # la liste des échecs récents de CETTE IP
        liste.append(evenement)  # on ajoute l'échec qu'on vient de lire
        # Fenêtre glissante : tant que le plus ancien échec est à plus de M minutes du nouveau,
        # il est « sorti » de la fenêtre, donc on le retire du début de la liste
        while evenement["date"] - liste[0]["date"] > fenetre:
            liste.pop(0)  # pop(0) enlève le premier élément (le plus ancien)

        # Il reste dans la liste uniquement des échecs qui tiennent dans M minutes : on compte
        if len(liste) >= nb_echecs:  # seuil N atteint → on déclenche une alerte
            debut, fin = liste[0]["date"], liste[-1]["date"]  # premier et dernier échec de la série
            comptes = sorted({e["compte"] for e in liste})  # comptes visés, sans doublon, triés
            alertes.append({
                # Identifiant stable : même règle + même IP + même début → même id à chaque analyse
                "id": identifiant_alerte("R1", evenement["ip"], date_en_texte(debut)),
                "regle": "R1",  # nom de la règle
                "date": date_en_texte(fin),  # date de l'alerte = moment du dernier échec
                "ip": evenement["ip"],  # IP suspecte
                "compte": ", ".join(comptes),  # comptes visés, séparés par des virgules
                "gravite": gravite,  # gravité lue dans config.json (MOYENNE par défaut)
                # Phrase lisible qui explique l'alerte (nombre d'échecs, IP, heures, seuil)
                "description": (f"{len(liste)} échecs de connexion depuis {evenement['ip']} "
                                f"entre {debut:%H:%M:%S} et {fin:%H:%M:%S} "  # :%H:%M:%S affiche l'heure
                                f"(seuil : {nb_echecs} en {fenetre_minutes} min)"),  # rappel du seuil
            })
            liste.clear()  # on vide la liste : il faudra N nouveaux échecs pour une nouvelle alerte
    return alertes  # toutes les alertes R1 trouvées


# R2 = force brute qui a RÉUSSI : le pirate a peut-être trouvé le mot de passe (plus grave)
def detecter_r2(evenements, nb_echecs, fenetre_minutes, gravite="HAUTE"):
    """R2 : connexion RÉUSSIE après au moins N échecs, même compte ET même IP,
    dans les M minutes qui précèdent la réussite.

    Méthode :
    - on parcourt les événements dans l'ordre chronologique ;
    - pour chaque couple (compte, IP), on garde la date de ses échecs ;
    - à chaque réussite, on compte les échecs des M dernières minutes ;
      si on en a au moins N → alerte ;
    - après une réussite, le compteur de ce couple repart à zéro.
    """
    fenetre = timedelta(minutes=fenetre_minutes)  # la durée M de la fenêtre
    dates_echecs = defaultdict(list)  # pour chaque couple (compte, IP) : la liste des dates d'échec
    alertes = []  # liste des alertes R2 trouvées

    # Ordre chronologique obligatoire : il faut avoir vu les échecs AVANT la réussite
    for evenement in sorted(evenements, key=lambda e: e["date"]):
        cle = (evenement["compte"], evenement["ip"])  # la clé est le couple (compte, IP)
        if evenement["type"] == "ECHEC":  # c'est un échec
            dates_echecs[cle].append(evenement["date"])  # on mémorise sa date pour ce couple
            continue  # et on passe à l'événement suivant

        # C'est une réussite
        # On garde seulement les échecs de ce couple qui ont eu lieu dans les M minutes avant la réussite
        recents = [d for d in dates_echecs[cle] if evenement["date"] - d <= fenetre]
        if len(recents) >= nb_echecs:  # au moins N échecs récents → connexion suspecte
            alertes.append({
                # Identifiant stable : règle + compte + IP + date de la réussite
                "id": identifiant_alerte("R2", evenement["compte"], evenement["ip"], date_en_texte(evenement["date"])),
                "regle": "R2",  # nom de la règle
                "date": date_en_texte(evenement["date"]),  # date de l'alerte = moment de la réussite
                "ip": evenement["ip"],  # IP qui a réussi à se connecter
                "compte": evenement["compte"],  # compte qui a été ouvert
                "gravite": gravite,  # gravité lue dans config.json (HAUTE par défaut)
                # Phrase lisible qui explique l'alerte
                "description": (f"Connexion réussie sur le compte {evenement['compte']} depuis {evenement['ip']} "
                                f"après {len(recents)} échecs en {fenetre_minutes} min "  # nombre d'échecs
                                f"(seuil : {nb_echecs})"),  # rappel du seuil N
            })
        dates_echecs[cle] = []  # après une réussite, on remet le compteur de ce couple à zéro
    return alertes  # toutes les alertes R2 trouvées


# Point d'entrée de la détection, appelé par le menu : applique R1 et/ou R2 selon la config
def detecter(evenements, regles):
    """Applique les règles actives de config.json et renvoie toutes les alertes, triées par date."""
    alertes = []  # on regroupe ici les alertes des deux règles
    r1, r2 = regles["R1"], regles["R2"]  # les réglages de chaque règle (seuil, fenêtre, gravité, actif)
    if r1["actif"]:  # R1 est activée dans config.json
        alertes += detecter_r1(evenements, r1["nb_echecs"], r1["fenetre_minutes"], r1["gravite"])  # on ajoute
    if r2["actif"]:  # R2 est activée dans config.json
        alertes += detecter_r2(evenements, r2["nb_echecs"], r2["fenetre_minutes"], r2["gravite"])  # on ajoute
    return sorted(alertes, key=lambda a: a["date"])  # toutes les alertes, de la plus ancienne à la plus récente
