"""F2 - Supervision simulée : lire UP/DOWN/ERROR dans un fichier de scénarios (sans réseau)."""
# FONCTIONNALITÉ F2 : pour chaque service de chaque machine, dire s'il marche
# (UP), s'il est arrêté (DOWN) ou s'il y a un problème (ERROR). Les résultats
# viennent d'un fichier de scénarios : aucun accès réseau, tout est simulé.

# datetime sert à vérifier qu'une date est bien écrite
from datetime import datetime

# on réutilise la lecture JSON
from src.fichiers import lire_json


def scenario_valide(s):
    """Vrai si le scénario a une machine, un port, une date valide et un statut connu."""
    # on essaie de lire la date du scénario
    try:
        # fromisoformat lit une date comme "2026-12-01T09:00:00"
        datetime.fromisoformat(s["date"])
    # date absente, mal écrite ou pas du texte -> scénario invalide
    except (KeyError, ValueError, TypeError):
        return False
    # il faut aussi une machine, un port et un statut connu (UP, DOWN ou ERROR)
    return "machine" in s and "port" in s and s.get("statut") in ("UP", "DOWN", "ERROR")


def chercher_statut(scenarios, machine, port):
    """Statut le plus récent pour cette machine et ce port, ou ERROR si rien trouvé."""
    # pour l'instant, on n'a trouvé aucun résultat
    trouve = None
    # on parcourt tous les scénarios
    for s in scenarios:
        # on garde seulement ceux de cette machine et de ce port
        if s["machine"] == machine["id"] and s["port"] == port:
            # les dates ISO se comparent comme du texte : la plus grande = la plus récente
            if trouve is None or s["date"] > trouve["date"]:
                # on retient ce résultat, plus récent que le précédent
                trouve = s
    # aucun résultat pour ce service...
    if trouve is None:
        # ... on ne peut pas dire qu'il marche : ERROR
        return "ERROR"
    # sinon on renvoie le statut le plus récent
    return trouve["statut"]


def superviser(machines, chemin_scenarios):
    """Renvoie (resultats, anomalies) : un résultat par service de chaque machine."""
    # ici on rangera les scénarios corrects
    scenarios = []
    # ici on rangera les scénarios ignorés, avec la raison
    anomalies = []
    # on lit le fichier de scénarios et on le parcourt
    for s in lire_json(chemin_scenarios):
        # si le scénario est correct...
        if scenario_valide(s):
            # ... on le garde
            scenarios.append(s)
        # sinon...
        else:
            # ... on le note dans les anomalies, et on continue
            anomalies.append(f"scénario ignoré (date ou statut invalide) : {s}")
    # ici on rangera un résultat par service
    resultats = []
    # pour chaque machine valide de l'inventaire...
    for machine in machines:
        # ... et pour chacun de ses services...
        for service in machine["services"]:
            # ... on ajoute une ligne de résultat
            resultats.append({
                # le nom de la machine
                "machine": machine["nom"],
                # son adresse IP
                "ip": machine["ip"],
                # le nom du service (ssh, http...)
                "service": service["nom"],
                # le port du service
                "port": service["port"],
                # son statut : UP, DOWN ou ERROR
                "statut": chercher_statut(scenarios, machine, service["port"]),
            })
    # on renvoie les résultats et les anomalies
    return resultats, anomalies


def bilan(resultats):
    """Compte UP / DOWN / ERROR et calcule le % de disponibilité (0 si aucun service)."""
    # nombre total de services contrôlés
    total = len(resultats)
    # nombre de services UP
    up = len([r for r in resultats if r["statut"] == "UP"])
    # nombre de services DOWN
    down = len([r for r in resultats if r["statut"] == "DOWN"])
    # nombre de services en ERROR
    erreur = len([r for r in resultats if r["statut"] == "ERROR"])
    # inventaire vide : aucun service
    if total == 0:
        # pas de division par zéro : on met 0 %
        pourcentage = 0
    # sinon...
    else:
        # % de disponibilité = UP / total x 100, arrondi (ex : 4 / 8 = 50 %)
        pourcentage = round(100 * up / total)
    # on renvoie le bilan sous forme de dictionnaire
    return {"total": total, "UP": up, "DOWN": down, "ERROR": erreur, "disponibilite": pourcentage}


def bilan_par_machine(resultats):
    """Un bilan pour chaque machine : {nom_machine: bilan}."""
    # on va regrouper les résultats par machine
    par_machine = {}
    # pour chaque résultat...
    for r in resultats:
        # ... on l'ajoute dans la liste de sa machine (créée si elle n'existe pas encore)
        par_machine.setdefault(r["machine"], []).append(r)
    # on calcule un bilan pour chaque machine
    return {nom: bilan(liste) for nom, liste in par_machine.items()}
