"""F4 + F5 - Alertes, incidents et sauvegarde JSON.

Toutes les données tiennent dans un dictionnaire :
    {"alertes": {id_alerte: alerte}, "incidents": {id_incident: incident}}
Il est sauvegardé dans un fichier JSON et relu au démarrage.
"""
import os
from datetime import datetime

from src.fichiers import ecrire_json, lire_json

# statut actuel -> le SEUL statut suivant autorisé (pas de saut d'étape)
TRANSITIONS = {"OPEN": "IN_PROGRESS", "IN_PROGRESS": "RESOLVED"}


def maintenant():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def charger(chemin):
    """Relit les alertes et incidents. Fichier absent = on démarre vide."""
    # premier lancement : pas encore de fichier, on démarre vide
    if not os.path.isfile(chemin):
        return {"alertes": {}, "incidents": {}}
    return lire_json(chemin)    # si le JSON est cassé : erreur, et on n'écrase rien


def sauvegarder(donnees, chemin):
    ecrire_json(donnees, chemin)


def ajouter_alertes(donnees, alertes):
    """Ajoute seulement les alertes pas encore connues. Renvoie le nombre de nouvelles.
    Une alerte a toujours le même id pour les mêmes événements : pas de doublon."""
    nouvelles = 0
    for alerte in alertes:
        # alerte déjà connue (même id) -> ignorée : pas de doublon
        if alerte["id"] not in donnees["alertes"]:
            alerte["incident"] = None
            donnees["alertes"][alerte["id"]] = alerte
            nouvelles += 1
    return nouvelles


def creer_incident(donnees, id_alerte):
    """Transforme une alerte en incident OPEN."""
    if id_alerte not in donnees["alertes"]:
        raise ValueError("alerte inconnue : " + id_alerte)
    alerte = donnees["alertes"][id_alerte]
    # une alerte ne peut créer qu'un seul incident
    if alerte["incident"] is not None:
        raise ValueError("cette alerte a déjà l'incident " + alerte["incident"])

    # INC-001, INC-002... ; un incident commence toujours en OPEN
    numero = len(donnees["incidents"]) + 1
    id_incident = f"INC-{numero:03d}"
    date = maintenant()
    donnees["incidents"][id_incident] = {
        "id": id_incident,
        "alerte": id_alerte,
        "ip": alerte["ip"],
        "gravite": alerte["gravite"],
        "description": alerte["description"],
        "statut": "OPEN",
        "creation": date,
        "modification": date,
        "historique": [date + " : création (OPEN)"],
    }
    alerte["incident"] = id_incident
    return id_incident


def changer_statut(donnees, id_incident, nouveau):
    """OPEN -> IN_PROGRESS -> RESOLVED. Tout le reste est refusé (ValueError)."""
    if id_incident not in donnees["incidents"]:
        raise ValueError("incident inconnu : " + id_incident)
    incident = donnees["incidents"][id_incident]
    actuel = incident["statut"]
    # le nouveau statut doit être celui autorisé par TRANSITIONS (ex : OPEN -> RESOLVED refusé)
    if TRANSITIONS.get(actuel) != nouveau:
        raise ValueError(f"transition interdite : {actuel} -> {nouveau}")
    # on change le statut, la date de modification et l'historique
    date = maintenant()
    incident["statut"] = nouveau
    incident["modification"] = date
    incident["historique"].append(f"{date} : {actuel} -> {nouveau}")
