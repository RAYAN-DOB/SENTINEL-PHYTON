"""F3 - Lecture des journaux SSH et détection des attaques (règles R1 et R2).

Trois formats de ligne sont acceptés :
  2026-12-01T10:00:05 srv-web sshd[1301]: Failed password for root from 203.0.113.10 port 51000 ssh2
  Dec  1 10:00:05 srv-web sshd[1301]: Failed password for root from 203.0.113.10 port 51000 ssh2
  2026-11-23 09:01:12 sshd: Failed password for admin from 192.168.10.15   (logs fournis sur Learn)
"""
# FONCTIONNALITÉ F3 : lire les journaux SSH, garder pour chaque connexion la date,
# le compte et l'IP, compter les échecs, et repérer les attaques avec 2 règles :
#   R1 = trop d'échecs d'une même IP en peu de temps (force brute)
#   R2 = connexion réussie juste après des échecs (compte peut-être piraté)

# os sert à savoir si un fichier de logs existe
import os
# datetime = une date ; timedelta = une durée (ex : 10 minutes)
from datetime import datetime, timedelta

# on réutilise la vérification d'IP de l'inventaire
from src.inventory import ip_valide

# le format syslog écrit le mois en anglais : on le traduit en numéro
MOIS = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}


# ---------------- Lecture d'une ligne ----------------

def lire_date(mots, annee):
    """Renvoie (date, mots_du_message) ou None si la date est illisible."""
    # on essaie de lire la date ; si ça échoue, on passe dans le "except"
    try:
        # 1er mot = un mois ("Dec") -> format syslog : "Dec  1 10:00:05 hote sshd[..]: message"
        if mots[0] in MOIS:
            # on coupe l'heure "10:00:05" en heures, minutes, secondes
            h, m, s = mots[2].split(":")
            # on fabrique la date (l'année vient de config.json car syslog ne l'écrit pas)
            date = datetime(annee, MOIS[mots[0]], int(mots[1]), int(h), int(m), int(s))
            # le message commence au 6e mot
            return date, mots[5:]
        # 2e mot = une heure "09:01:12" -> format des logs du prof : "2026-11-23 09:01:12 sshd: message"
        if len(mots) > 1 and mots[1].count(":") == 2:
            # on recolle la date et l'heure pour ne pas perdre l'heure
            date = datetime.fromisoformat(mots[0] + " " + mots[1])
            # le message commence au 4e mot (après "sshd:")
            return date, mots[3:]
        # sinon format ISO : "2026-12-01T10:00:05 hote sshd[..]: message"
        date = datetime.fromisoformat(mots[0][:19])
        # le message commence au 4e mot
        return date, mots[3:]
    # date illisible ou ligne trop courte
    except (ValueError, IndexError):
        # None = ligne non reconnue
        return None


def mot_apres(mots, repere):
    """Le mot qui suit 'repere' dans la liste (ex : le mot après 'from' = l'IP)."""
    # si le mot repère est dans la ligne...
    if repere in mots:
        # ... on trouve sa position
        position = mots.index(repere)
        # s'il y a bien un mot après lui...
        if position + 1 < len(mots):
            # ... on le renvoie
            return mots[position + 1]
    # sinon : rien trouvé
    return None


def lire_ligne(ligne, annee):
    """Transforme une ligne en événement {date, compte, ip, type}.
    Renvoie "AUTRE" pour une ligne sshd sans intérêt, None pour une ligne non reconnue."""
    # on coupe la ligne en mots (aux espaces)
    mots = ligne.split()
    # on lit la date et on récupère le message
    resultat = lire_date(mots, annee)
    # date illisible...
    if resultat is None:
        # ... ligne non reconnue
        return None
    # on sépare la date et les mots du message
    date, message = resultat
    # message vide...
    if not message:
        # ... ligne non reconnue
        return None

    # le message commence par "Failed" : c'est un échec de connexion
    if message[0] == "Failed":
        type_evt = "ECHEC"
    # le message commence par "Accepted" : c'est une connexion réussie
    elif message[0] == "Accepted":
        type_evt = "SUCCES"
    # autre message sshd (ex : "Connection closed", "Invalid user") : sans intérêt
    else:
        # "Invalid user" n'est pas compté, sinon le même essai compterait 2 fois
        return "AUTRE"

    # le compte est le mot après "for"
    compte = mot_apres(message, "for")
    # "Failed password for invalid user bob" : le mot après "for" est "invalid"...
    if compte == "invalid":
        # ... donc le vrai compte est le mot après "user" (bob)
        compte = mot_apres(message, "user")
    # l'IP est le mot après "from"
    ip = mot_apres(message, "from")
    # compte ou IP absent, ou IP fausse...
    if compte is None or ip is None or not ip_valide(ip):
        # ... ligne non reconnue
        return None
    # on renvoie l'événement avec les 4 informations utiles
    return {"date": date, "compte": compte, "ip": ip, "type": type_evt}


# ---------------- Lecture des fichiers ----------------

def analyser_fichiers(chemins, annee):
    """Lit tous les fichiers. Renvoie (evenements triés par date, statistiques)."""
    # ici on rangera les événements reconnus
    evenements = []
    # ici on retient les lignes déjà lues (pour repérer les doublons)
    deja_vues = set()
    # les compteurs affichés à l'écran
    stats = {"lignes": 0, "evenements": 0, "non_reconnues": 0, "doublons": 0, "introuvables": []}

    # pour chaque fichier de logs donné dans config.json...
    for chemin in chemins:
        # s'il n'existe pas...
        if not os.path.isfile(chemin):
            # ... on le note (message [ERREUR] dans le menu)...
            stats["introuvables"].append(chemin)
            # ... et on passe au fichier suivant, sans planter
            continue
        # on ouvre le fichier ; errors="replace" évite de planter sur un caractère bizarre
        with open(chemin, encoding="utf-8", errors="replace") as f:
            # on lit le fichier ligne par ligne
            for ligne in f:
                # on enlève les espaces et le retour à la ligne au début et à la fin
                ligne = ligne.strip()
                # ligne vide...
                if ligne == "":
                    # ... rien à faire, ligne suivante
                    continue
                # une ligne de plus
                stats["lignes"] += 1
                # exactement la même ligne déjà lue...
                if ligne in deja_vues:
                    # ... c'est un doublon : on le compte...
                    stats["doublons"] += 1
                    # ... et on ne la traite pas une 2e fois
                    continue
                # on retient cette ligne
                deja_vues.add(ligne)
                # on transforme la ligne en événement
                evt = lire_ligne(ligne, annee)
                # ligne illisible...
                if evt is None:
                    # ... comptée dans « non reconnues » : jamais supprimée en silence
                    stats["non_reconnues"] += 1
                # vrai événement (échec ou succès)...
                elif evt != "AUTRE":
                    # ... on le garde
                    evenements.append(evt)

    # on trie les événements par date : l'ordre des lignes dans le fichier ne compte plus
    evenements.sort(key=lambda e: e["date"])
    # nombre d'événements gardés
    stats["evenements"] = len(evenements)
    # on renvoie les événements et les statistiques
    return evenements, stats


def echecs_par(evenements, cle):
    """Nombre d'échecs par IP (cle="ip") ou par compte (cle="compte")."""
    # dictionnaire : IP (ou compte) -> nombre d'échecs
    compteur = {}
    # pour chaque événement...
    for e in evenements:
        # ... si c'est un échec...
        if e["type"] == "ECHEC":
            # ... on ajoute 1 au compteur de cette IP (ou de ce compte), 0 au départ
            compteur[e[cle]] = compteur.get(e[cle], 0) + 1
    # on renvoie les compteurs
    return compteur


def top3_ip(evenements):
    """Les 3 IP avec le plus d'échecs : liste de (ip, nombre)."""
    # nombre d'échecs par IP
    compteur = echecs_par(evenements, "ip")
    # on trie du plus grand au plus petit nombre d'échecs, et on garde les 3 premières
    return sorted(compteur.items(), key=lambda x: x[1], reverse=True)[:3]


# ---------------- Règles de détection ----------------

def regle_r1(evenements, seuil, minutes):
    """R1 : une IP fait au moins 'seuil' échecs en 'minutes' minutes."""
    # la durée de la fenêtre (ex : 10 minutes)
    fenetre = timedelta(minutes=minutes)
    # dictionnaire : IP -> liste des dates de ses échecs
    dates_par_ip = {}
    # pour chaque événement...
    for e in evenements:
        # ... si c'est un échec...
        if e["type"] == "ECHEC":
            # ... on ajoute sa date dans la liste de son IP
            dates_par_ip.setdefault(e["ip"], []).append(e["date"])

    # ici on rangera les alertes R1
    alertes = []
    # pour chaque IP et ses dates d'échec...
    for ip, dates in dates_par_ip.items():
        # ... on trie les dates de la plus ancienne à la plus récente
        dates.sort()
        # fin de la dernière rafale déjà signalée (aucune au départ)
        fin_derniere_alerte = None
        # chaque échec peut être le début d'une fenêtre
        for debut in dates:
            # si cet échec fait partie d'une rafale déjà signalée...
            if fin_derniere_alerte is not None and debut <= fin_derniere_alerte:
                # ... on le saute : pas de 2e alerte pour la même attaque
                continue
            # les échecs entre « debut » et « debut + 10 minutes »
            dans_fenetre = [d for d in dates if debut <= d <= debut + fenetre]
            # s'il y en a au moins « seuil » (ex : 5)...
            if len(dans_fenetre) >= seuil:
                # ... on crée une alerte
                alertes.append({
                    # identifiant = règle + IP + date : la même attaque a toujours le même id (pas de doublon)
                    "id": f"R1-{ip}-{debut:%Y%m%d%H%M%S}",
                    # la règle, la date, l'IP et la gravité de l'alerte
                    "regle": "R1", "date": str(debut), "ip": ip, "gravite": "MOYENNE",
                    # la phrase qui explique l'alerte
                    "description": f"{len(dans_fenetre)} échecs depuis {ip} en {minutes} min",
                })
                # on retient la fin de cette rafale
                fin_derniere_alerte = dans_fenetre[-1]
    # on renvoie les alertes R1
    return alertes


def regle_r2(evenements, seuil, minutes):
    """R2 : connexion réussie après au moins 'seuil' échecs (même compte + même IP) en 'minutes' minutes."""
    # la durée de la fenêtre (ex : 10 minutes)
    fenetre = timedelta(minutes=minutes)
    # ici on rangera les alertes R2
    alertes = []
    # on regarde chaque événement...
    for succes in evenements:
        # ... et on ne garde que les connexions réussies
        if succes["type"] != "SUCCES":
            continue
        # les échecs du même compte et de la même IP dans les 10 minutes avant ce succès
        echecs_avant = [e for e in evenements
                        # c'est un échec
                        if e["type"] == "ECHEC"
                        # même compte et même IP que le succès
                        and e["compte"] == succes["compte"] and e["ip"] == succes["ip"]
                        # dans la fenêtre de temps juste avant le succès
                        and succes["date"] - fenetre <= e["date"] <= succes["date"]]
        # s'il y en a au moins « seuil » (ex : 3)...
        if len(echecs_avant) >= seuil:
            # ... le mot de passe a peut-être été trouvé : alerte CRITIQUE
            alertes.append({
                # identifiant = règle + IP + compte + date : pas de doublon
                "id": f"R2-{succes['ip']}-{succes['compte']}-{succes['date']:%Y%m%d%H%M%S}",
                # la règle, la date, l'IP et la gravité
                "regle": "R2", "date": str(succes["date"]), "ip": succes["ip"], "gravite": "CRITIQUE",
                # la phrase qui explique l'alerte
                "description": f"connexion réussie sur {succes['compte']} après "
                               f"{len(echecs_avant)} échecs en {minutes} min",
            })
    # on renvoie les alertes R2
    return alertes
