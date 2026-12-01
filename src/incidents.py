"""
incidents.py — F4 (alertes et incidents) + sauvegarde JSON des incidents (F5).

Toutes les alertes et tous les incidents sont rangés dans une « base » :
{
  "alertes":   { "R1-3f9a0c2b1d": {...}, ... },   (rangées par identifiant)
  "incidents": { "INC-0001": {...}, ... },
  "compteur_incidents": 1                         (pour numéroter le suivant)
}
Cette base est sauvegardée dans out/incidents.json et rechargée au démarrage.

Cycle de vie d'un incident (aucun retour en arrière, aucun saut) :
    OPEN  →  IN_PROGRESS  →  RESOLVED
"""

# COMMENT LIRE CE FICHIER :
# 1) La "base" est un simple dictionnaire Python (alertes + incidents + compteur) ; elle est
#    sauvegardée dans un fichier JSON pour retrouver les incidents au prochain lancement.
# 2) Les alertes viennent de l'analyse des journaux ; une alerte peut devenir un incident (OPEN).
# 3) changer_statut() fait avancer un incident OPEN -> IN_PROGRESS -> RESOLVED et note chaque
#    étape dans son historique ; toute autre transition est refusée avec une ErreurMetier.

# shutil sert à copier un fichier (copie de sécurité d'une base abîmée).
import shutil
# datetime sert à mettre la date et l'heure dans le nom de la copie de sécurité.
from datetime import datetime
# Path pour manipuler le chemin du fichier JSON.
from pathlib import Path

# Nos outils : les deux erreurs maison, l'écriture/lecture JSON et la date actuelle.
from .outils import ErreurDonnees, ErreurMetier, ecrire_json, lire_json, maintenant

# Pour chaque statut : vers quels statuts a-t-on le droit d'aller ?
# C'est la "règle métier" du cycle de vie : on ne peut qu'avancer d'une seule étape.
TRANSITIONS = {
    "OPEN": ("IN_PROGRESS",),  # un incident ouvert peut seulement être pris en charge
    "IN_PROGRESS": ("RESOLVED",),  # un incident en cours peut seulement être résolu
    "RESOLVED": (),  # un incident résolu est clos : plus aucun changement possible
}


# ---------------------------------------------------------------------------
# Base : création, chargement, sauvegarde
# ---------------------------------------------------------------------------

def base_vide():
    """Renvoie une base sans alerte ni incident."""
    # Structure de départ : deux dictionnaires vides et un compteur à 0.
    return {"alertes": {}, "incidents": {}, "compteur_incidents": 0}


def charger_base(chemin):
    """Recharge les alertes et incidents sauvegardés.

    Renvoie (base, avertissement).
    - Fichier absent (premier lancement) : base vide, pas d'avertissement.
    - Fichier abîmé : on en fait une COPIE DE SÉCURITÉ avant de repartir
      d'une base vide, pour ne jamais perdre de données.
    """
    chemin = Path(chemin)  # conversion en objet Path
    # Premier lancement : le fichier n'existe pas encore, ce n'est pas une erreur.
    if not chemin.exists():
        return base_vide(), None  # base vide et pas d'avertissement

    try:  # on essaie de relire la base sauvegardée
        base = lire_json(chemin)  # lève ErreurDonnees si le JSON est cassé
        # On vérifie aussi la structure : un dictionnaire avec "alertes" et "incidents" en dictionnaires.
        if not isinstance(base, dict) or not isinstance(base.get("alertes"), dict) or not isinstance(base.get("incidents"), dict):
            raise ErreurDonnees(f"{chemin} n'a pas la structure attendue (alertes / incidents).")
    except ErreurDonnees as erreur:  # fichier illisible ou mal structuré
        # On prépare le nom de la copie : incidents.json.corrompu-AAAAMMJJ-HHMMSS.
        copie = chemin.with_name(f"{chemin.name}.corrompu-{datetime.now():%Y%m%d-%H%M%S}")
        shutil.copy2(chemin, copie)  # on garde l'ancien fichier de côté pour ne rien perdre
        # On repart d'une base vide et on renvoie un message pour prévenir l'utilisateur.
        return base_vide(), f"{erreur} Copie de sécurité : {copie.name}. On repart d'une base vide."

    # Si un ancien fichier n'a pas de compteur, on le recrée à partir du nombre d'incidents.
    base.setdefault("compteur_incidents", len(base["incidents"]))
    return base, None  # base rechargée, pas d'avertissement


def sauvegarder_base(base, chemin):
    """Sauvegarde la base dans le fichier JSON (écriture sans risque, voir outils.ecrire_json)."""
    # ecrire_json écrit d'abord un fichier temporaire puis le renomme : pas de fichier à moitié écrit.
    ecrire_json(chemin, base)


# ---------------------------------------------------------------------------
# Alertes
# ---------------------------------------------------------------------------

def ajouter_alertes(base, alertes):
    """Ajoute les nouvelles alertes à la base.

    Une alerte dont l'identifiant est déjà connu est ignorée :
    relancer l'analyse sur les mêmes journaux ne crée donc pas de doublon.
    Renvoie le nombre d'alertes réellement ajoutées.
    """
    nouvelles = 0  # compteur des alertes vraiment ajoutées
    for alerte in alertes:  # on passe chaque alerte détectée
        if alerte["id"] not in base["alertes"]:  # identifiant jamais vu : c'est une nouvelle alerte
            # On copie l'alerte ("**") en ajoutant "incident": None (pas encore d'incident lié).
            base["alertes"][alerte["id"]] = {**alerte, "incident": None}
            nouvelles += 1  # une alerte de plus
    return nouvelles  # utile pour afficher "X nouvelles alertes"


def lister_alertes(base, sans_incident_seulement=False):
    """Renvoie les alertes triées par date (éventuellement seulement celles sans incident)."""
    # On trie les alertes de la plus ancienne à la plus récente (la date sert de clé de tri).
    alertes = sorted(base["alertes"].values(), key=lambda a: a["date"])
    if sans_incident_seulement:  # option : ne garder que les alertes pas encore converties
        alertes = [a for a in alertes if not a.get("incident")]  # "incident" vaut None pour celles-là
    return alertes  # liste triée


# ---------------------------------------------------------------------------
# Incidents
# ---------------------------------------------------------------------------

def creer_incident(base, id_alerte):
    """Convertit une alerte en incident (statut OPEN).

    Refuse (ErreurMetier) :
    - une alerte qui n'existe pas ;
    - une alerte qui a déjà son incident (pas de doublon).
    """
    id_alerte = str(id_alerte).strip()  # on nettoie l'identifiant tapé par l'utilisateur
    alerte = base["alertes"].get(id_alerte)  # on cherche l'alerte (None si elle n'existe pas)
    if alerte is None:  # alerte inconnue : on refuse avec une erreur métier
        raise ErreurMetier(f"Alerte inconnue : {id_alerte}")
    # Une alerte ne peut donner qu'un seul incident : on évite les doublons.
    if alerte.get("incident"):
        raise ErreurMetier(f"L'alerte {id_alerte} a déjà un incident : {alerte['incident']}")

    base["compteur_incidents"] += 1  # on augmente le compteur pour avoir un numéro unique
    # Identifiant sur 4 chiffres : INC-0001, INC-0002... ({:04d} complète avec des zéros).
    identifiant = f"INC-{base['compteur_incidents']:04d}"
    date = maintenant()  # date de création de l'incident
    # L'incident reprend les informations utiles de l'alerte et démarre au statut OPEN.
    incident = {
        "id": identifiant,
        "alerte_id": id_alerte,  # lien vers l'alerte d'origine
        "regle": alerte["regle"],  # règle de détection qui a déclenché l'alerte
        "ip": alerte["ip"],
        "compte": alerte["compte"],
        "gravite": alerte["gravite"],
        "description": alerte["description"],
        "statut": "OPEN",  # tout incident commence au statut OPEN
        "date_creation": date,
        "date_modification": date,  # identique à la création pour l'instant
        # L'historique garde la trace de chaque étape ; la première est la création.
        "historique": [{"date": date, "action": "création", "statut": "OPEN"}],
    }
    base["incidents"][identifiant] = incident  # on range l'incident dans la base
    alerte["incident"] = identifiant  # on marque l'alerte comme convertie (évite un 2e incident)
    return incident  # on renvoie l'incident créé pour l'afficher


def convertir_toutes_les_alertes(base):
    """Crée un incident pour chaque alerte qui n'en a pas encore. Renvoie les incidents créés."""
    # On crée un incident pour chaque alerte sans incident, et on renvoie la liste des incidents créés.
    return [creer_incident(base, alerte["id"]) for alerte in lister_alertes(base, sans_incident_seulement=True)]


def obtenir_incident(base, id_incident):
    """Renvoie un incident, ou lève ErreurMetier s'il n'existe pas.

    On ne crée JAMAIS d'incident « au passage » pour un identifiant inconnu.
    """
    # On nettoie et on met en majuscules pour accepter "inc-0001" comme "INC-0001".
    id_incident = str(id_incident).strip().upper()
    incident = base["incidents"].get(id_incident)  # None si l'identifiant n'existe pas
    if incident is None:  # incident inconnu : on refuse clairement
        raise ErreurMetier(f"Incident inconnu : {id_incident}")
    return incident  # l'incident trouvé


def changer_statut(base, id_incident, nouveau_statut, commentaire=""):
    """Fait avancer un incident : OPEN → IN_PROGRESS → RESOLVED.

    Refuse (ErreurMetier) un statut inconnu ou une transition interdite.
    Met à jour la date de modification et l'historique.
    """
    incident = obtenir_incident(base, id_incident)  # lève ErreurMetier si l'incident n'existe pas
    nouveau_statut = str(nouveau_statut).strip().upper()  # on accepte "resolved" ou "Resolved"
    # Le statut demandé doit faire partie des statuts connus (OPEN, IN_PROGRESS, RESOLVED).
    if nouveau_statut not in TRANSITIONS:
        raise ErreurMetier(f"Statut inconnu : {nouveau_statut} (attendu : {', '.join(TRANSITIONS)})")

    actuel = incident["statut"]  # statut avant le changement
    # On vérifie dans TRANSITIONS que ce passage est autorisé. On lève une ErreurMetier pour les
    # transitions interdites (retour en arrière, saut d'étape, incident clos) afin de garder un
    # suivi cohérent : l'interface affiche le message au lieu de planter.
    if nouveau_statut not in TRANSITIONS[actuel]:
        # On prépare la liste des statuts possibles pour aider l'utilisateur ("aucun" si clos).
        autorises = ", ".join(TRANSITIONS[actuel]) or "aucun (incident clos)"
        raise ErreurMetier(f"Transition interdite : {actuel} → {nouveau_statut}. Possible depuis {actuel} : {autorises}")

    date = maintenant()  # date du changement
    incident["statut"] = nouveau_statut  # on applique le nouveau statut
    incident["date_modification"] = date  # on retient quand l'incident a été modifié
    # Nouvelle entrée d'historique : quand, quel passage (ex : OPEN → IN_PROGRESS), et le statut atteint.
    entree = {"date": date, "action": f"{actuel} → {nouveau_statut}", "statut": nouveau_statut}
    if commentaire:  # le commentaire est facultatif : on l'ajoute seulement s'il est rempli
        entree["commentaire"] = commentaire
    incident["historique"].append(entree)  # on ajoute l'étape à la fin de l'historique
    return incident  # l'incident mis à jour (la sauvegarde JSON est faite par l'appelant)


def lister_incidents(base, statut=None):
    """Renvoie les incidents triés par identifiant (éventuellement filtrés par statut)."""
    # Tri par identifiant : INC-0001, INC-0002... (le format sur 4 chiffres garde le bon ordre).
    incidents = sorted(base["incidents"].values(), key=lambda i: i["id"])
    if statut:  # filtre facultatif par statut
        # On ne garde que les incidents du statut demandé (mis en majuscules pour comparer).
        incidents = [i for i in incidents if i["statut"] == statut.strip().upper()]
    return incidents  # liste triée (et filtrée si demandé)
