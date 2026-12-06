"""F4 + F5 - Alertes, incidents et sauvegarde JSON.

Toutes les données tiennent dans un dictionnaire :
    {"alertes": {id_alerte: alerte}, "incidents": {id_incident: incident}}
Il est sauvegardé dans un fichier JSON et relu au démarrage.
"""
# FONCTIONNALITÉ F4 : transformer une alerte en incident et le faire avancer
# OPEN -> IN_PROGRESS -> RESOLVED, sans saut d'étape.
# FONCTIONNALITÉ F5 : tout sauvegarder dans un fichier JSON pour ne rien perdre
# quand on relance le programme.

# os sert à savoir si le fichier de sauvegarde existe
import os
# datetime sert à noter la date et l'heure des changements
from datetime import datetime

# on réutilise la lecture et l'écriture JSON
from src.fichiers import ecrire_json, lire_json

# statut actuel -> le SEUL statut suivant autorisé (RESOLVED n'a pas de suivant)
TRANSITIONS = {"OPEN": "IN_PROGRESS", "IN_PROGRESS": "RESOLVED"}


def maintenant():
    # renvoie la date et l'heure actuelles, ex : "2026-12-07 10:05:00"
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def charger(chemin):
    """Relit les alertes et incidents. Fichier absent = on démarre vide."""
    # au tout premier lancement, le fichier n'existe pas encore...
    if not os.path.isfile(chemin):
        # ... on démarre avec aucune alerte et aucun incident
        return {"alertes": {}, "incidents": {}}
    # sinon on relit le fichier : on retrouve tout (si le JSON est cassé : erreur, et on n'écrase rien)
    return lire_json(chemin)


def sauvegarder(donnees, chemin):
    # on écrit toutes les alertes et tous les incidents dans le fichier JSON
    ecrire_json(donnees, chemin)


def ajouter_alertes(donnees, alertes):
    """Ajoute seulement les alertes pas encore connues. Renvoie le nombre de nouvelles.
    Une alerte a toujours le même id pour les mêmes événements : pas de doublon."""
    # compteur des alertes vraiment nouvelles
    nouvelles = 0
    # pour chaque alerte trouvée par l'analyse...
    for alerte in alertes:
        # ... si son identifiant n'est pas encore connu (sinon : doublon, on l'ignore)
        if alerte["id"] not in donnees["alertes"]:
            # pas encore d'incident lié à cette alerte
            alerte["incident"] = None
            # on range l'alerte, rangée sous son identifiant
            donnees["alertes"][alerte["id"]] = alerte
            # une nouvelle alerte de plus
            nouvelles += 1
    # on renvoie le nombre de nouvelles alertes (0 au 2e lancement)
    return nouvelles


def creer_incident(donnees, id_alerte):
    """Transforme une alerte en incident OPEN."""
    # l'alerte doit exister...
    if id_alerte not in donnees["alertes"]:
        # ... sinon on refuse (main.py affiche [REFUSÉ])
        raise ValueError("alerte inconnue : " + id_alerte)
    # on récupère l'alerte
    alerte = donnees["alertes"][id_alerte]
    # si elle a déjà un incident...
    if alerte["incident"] is not None:
        # ... on refuse : pas de doublon d'incident
        raise ValueError("cette alerte a déjà l'incident " + alerte["incident"])

    # numéro du nouvel incident = nombre d'incidents existants + 1
    numero = len(donnees["incidents"]) + 1
    # identifiant sur 3 chiffres : INC-001, INC-002...
    id_incident = f"INC-{numero:03d}"
    # date et heure de création
    date = maintenant()
    # on crée la fiche de l'incident
    donnees["incidents"][id_incident] = {
        # son identifiant
        "id": id_incident,
        # l'alerte d'origine
        "alerte": id_alerte,
        # l'IP de l'attaquant
        "ip": alerte["ip"],
        # la gravité (CRITIQUE, MOYENNE...)
        "gravite": alerte["gravite"],
        # ce qui s'est passé
        "description": alerte["description"],
        # tout incident commence en OPEN
        "statut": "OPEN",
        # date de création
        "creation": date,
        # date de dernière modification
        "modification": date,
        # l'historique des changements, en commençant par la création
        "historique": [date + " : création (OPEN)"],
    }
    # on note dans l'alerte qu'elle a maintenant un incident
    alerte["incident"] = id_incident
    # on renvoie l'identifiant du nouvel incident
    return id_incident


def changer_statut(donnees, id_incident, nouveau):
    """OPEN -> IN_PROGRESS -> RESOLVED. Tout le reste est refusé (ValueError)."""
    # l'incident doit exister...
    if id_incident not in donnees["incidents"]:
        # ... sinon on refuse (ex : INC-099)
        raise ValueError("incident inconnu : " + id_incident)
    # on récupère l'incident
    incident = donnees["incidents"][id_incident]
    # son statut actuel
    actuel = incident["statut"]
    # le nouveau statut doit être le seul suivant autorisé par TRANSITIONS...
    if TRANSITIONS.get(actuel) != nouveau:
        # ... sinon on refuse (ex : OPEN -> RESOLVED)
        raise ValueError(f"transition interdite : {actuel} -> {nouveau}")
    # date et heure du changement
    date = maintenant()
    # on change le statut
    incident["statut"] = nouveau
    # on met à jour la date de modification
    incident["modification"] = date
    # on ajoute une ligne dans l'historique
    incident["historique"].append(f"{date} : {actuel} -> {nouveau}")
