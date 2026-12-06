"""F3 - Lecture des journaux SSH et détection des attaques (règles R1 et R2).

Deux formats de ligne sont acceptés :
  2026-12-01T10:00:05 srv-web sshd[1301]: Failed password for root from 203.0.113.10 port 51000 ssh2
  Dec  1 10:00:05 srv-web sshd[1301]: Failed password for root from 203.0.113.10 port 51000 ssh2
"""
import os
from datetime import datetime, timedelta

from src.inventory import ip_valide

# le format syslog écrit le mois en anglais : on le traduit en numéro
MOIS = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}


# ---------------- Lecture d'une ligne ----------------

def lire_date(mots, annee):
    """Renvoie (date, mots_du_message) ou None si la date est illisible."""
    try:
        if mots[0] in MOIS:                      # format "Dec  1 10:00:05 hote sshd[..]: message"
            h, m, s = mots[2].split(":")
            date = datetime(annee, MOIS[mots[0]], int(mots[1]), int(h), int(m), int(s))
            return date, mots[5:]
        date = datetime.fromisoformat(mots[0][:19])   # format "2026-12-01T10:00:05 hote sshd[..]: message"
        return date, mots[3:]
    except (ValueError, IndexError):
        return None


def mot_apres(mots, repere):
    """Le mot qui suit 'repere' dans la liste (ex : le mot après 'from' = l'IP)."""
    if repere in mots:
        position = mots.index(repere)
        if position + 1 < len(mots):
            return mots[position + 1]
    return None


def lire_ligne(ligne, annee):
    """Transforme une ligne en événement {date, compte, ip, type}.
    Renvoie "AUTRE" pour une ligne sshd sans intérêt, None pour une ligne non reconnue."""
    # on coupe la ligne en mots, puis on lit la date
    mots = ligne.split()
    resultat = lire_date(mots, annee)
    if resultat is None:
        return None
    date, message = resultat
    if not message:
        return None

    # "Failed" = échec, "Accepted" = succès, le reste ne nous intéresse pas
    if message[0] == "Failed":
        type_evt = "ECHEC"
    elif message[0] == "Accepted":
        type_evt = "SUCCES"
    else:
        return "AUTRE"           # ex : "Connection closed", "Invalid user" (pas compté comme échec)

    # le compte est le mot après "for", l'IP est le mot après "from"
    compte = mot_apres(message, "for")
    if compte == "invalid":      # "Failed password for invalid user bob" -> le compte est bob
        compte = mot_apres(message, "user")
    ip = mot_apres(message, "from")
    if compte is None or ip is None or not ip_valide(ip):
        return None
    return {"date": date, "compte": compte, "ip": ip, "type": type_evt}


# ---------------- Lecture des fichiers ----------------

def analyser_fichiers(chemins, annee):
    """Lit tous les fichiers. Renvoie (evenements triés par date, statistiques)."""
    evenements = []
    deja_vues = set()
    stats = {"lignes": 0, "evenements": 0, "non_reconnues": 0, "doublons": 0, "introuvables": []}

    for chemin in chemins:
        # fichier absent : noté, et on passe au suivant sans planter
        if not os.path.isfile(chemin):
            stats["introuvables"].append(chemin)
            continue
        with open(chemin, encoding="utf-8", errors="replace") as f:
            for ligne in f:
                ligne = ligne.strip()
                if ligne == "":
                    continue                          # ligne vide : rien à faire
                stats["lignes"] += 1
                if ligne in deja_vues:                # exactement la même ligne déjà lue
                    stats["doublons"] += 1
                    continue
                deja_vues.add(ligne)
                evt = lire_ligne(ligne, annee)
                if evt is None:
                    stats["non_reconnues"] += 1        # comptée, pas supprimée en silence
                elif evt != "AUTRE":
                    evenements.append(evt)

    evenements.sort(key=lambda e: e["date"])          # l'ordre du fichier ne compte plus
    stats["evenements"] = len(evenements)
    return evenements, stats


def echecs_par(evenements, cle):
    """Nombre d'échecs par IP (cle="ip") ou par compte (cle="compte")."""
    compteur = {}
    for e in evenements:
        if e["type"] == "ECHEC":
            compteur[e[cle]] = compteur.get(e[cle], 0) + 1
    return compteur


def top3_ip(evenements):
    """Les 3 IP avec le plus d'échecs : liste de (ip, nombre)."""
    compteur = echecs_par(evenements, "ip")
    return sorted(compteur.items(), key=lambda x: x[1], reverse=True)[:3]


# ---------------- Règles de détection ----------------

def regle_r1(evenements, seuil, minutes):
    """R1 : une IP fait au moins 'seuil' échecs en 'minutes' minutes."""
    fenetre = timedelta(minutes=minutes)
    # on range les dates d'échec par IP
    dates_par_ip = {}
    for e in evenements:
        if e["type"] == "ECHEC":
            dates_par_ip.setdefault(e["ip"], []).append(e["date"])

    alertes = []
    for ip, dates in dates_par_ip.items():
        dates.sort()
        fin_derniere_alerte = None
        for debut in dates:
            if fin_derniere_alerte is not None and debut <= fin_derniere_alerte:
                continue                    # déjà dans une rafale signalée : pas de 2e alerte
            # échecs de cette IP entre "debut" et "debut + M minutes"
            dans_fenetre = [d for d in dates if debut <= d <= debut + fenetre]
            if len(dans_fenetre) >= seuil:
                # id = règle + IP + date : la même attaque garde le même id (pas de doublon)
                alertes.append({
                    "id": f"R1-{ip}-{debut:%Y%m%d%H%M%S}",
                    "regle": "R1", "date": str(debut), "ip": ip, "gravite": "MOYENNE",
                    "description": f"{len(dans_fenetre)} échecs depuis {ip} en {minutes} min",
                })
                fin_derniere_alerte = dans_fenetre[-1]
    return alertes


def regle_r2(evenements, seuil, minutes):
    """R2 : connexion réussie après au moins 'seuil' échecs (même compte + même IP) en 'minutes' minutes."""
    fenetre = timedelta(minutes=minutes)
    alertes = []
    for succes in evenements:
        if succes["type"] != "SUCCES":
            continue
        # échecs du même compte et de la même IP dans les M minutes avant ce succès
        echecs_avant = [e for e in evenements
                        if e["type"] == "ECHEC"
                        and e["compte"] == succes["compte"] and e["ip"] == succes["ip"]
                        and succes["date"] - fenetre <= e["date"] <= succes["date"]]
        if len(echecs_avant) >= seuil:
            alertes.append({
                "id": f"R2-{succes['ip']}-{succes['compte']}-{succes['date']:%Y%m%d%H%M%S}",
                "regle": "R2", "date": str(succes["date"]), "ip": succes["ip"], "gravite": "CRITIQUE",
                "description": f"connexion réussie sur {succes['compte']} après "
                               f"{len(echecs_avant)} échecs en {minutes} min",
            })
    return alertes
