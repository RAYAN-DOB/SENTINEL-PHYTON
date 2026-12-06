"""F2 - Supervision simulée : lire UP/DOWN/ERROR dans un fichier de scénarios (sans réseau)."""
from datetime import datetime

from src.fichiers import lire_json


def scenario_valide(s):
    """Vrai si le scénario a une machine, un port, une date valide et un statut connu."""
    try:
        datetime.fromisoformat(s["date"])
    except (KeyError, ValueError, TypeError):
        return False
    return "machine" in s and "port" in s and s.get("statut") in ("UP", "DOWN", "ERROR")


def chercher_statut(scenarios, machine, port):
    """Statut le plus récent pour cette machine et ce port, ou ERROR si rien trouvé."""
    # on garde le résultat le plus récent pour cette machine et ce port
    trouve = None
    for s in scenarios:
        if s["machine"] == machine["id"] and s["port"] == port:
            # les dates ISO se comparent comme du texte : la plus grande = la plus récente
            if trouve is None or s["date"] > trouve["date"]:
                trouve = s
    # aucun résultat : on ne peut pas dire que le service marche
    if trouve is None:
        return "ERROR"
    return trouve["statut"]


def superviser(machines, chemin_scenarios):
    """Renvoie (resultats, anomalies) : un résultat par service de chaque machine."""
    scenarios = []
    anomalies = []
    # un scénario invalide est ignoré et noté, sans bloquer les autres
    for s in lire_json(chemin_scenarios):
        if scenario_valide(s):
            scenarios.append(s)
        else:
            anomalies.append(f"scénario ignoré (date ou statut invalide) : {s}")
    # un résultat par service de chaque machine
    resultats = []
    for machine in machines:
        for service in machine["services"]:
            resultats.append({
                "machine": machine["nom"],
                "ip": machine["ip"],
                "service": service["nom"],
                "port": service["port"],
                "statut": chercher_statut(scenarios, machine, service["port"]),
            })
    return resultats, anomalies


def bilan(resultats):
    """Compte UP / DOWN / ERROR et calcule le % de disponibilité (0 si aucun service)."""
    total = len(resultats)
    up = len([r for r in resultats if r["statut"] == "UP"])
    down = len([r for r in resultats if r["statut"] == "DOWN"])
    erreur = len([r for r in resultats if r["statut"] == "ERROR"])
    if total == 0:
        pourcentage = 0          # pas de division par zéro
    else:
        pourcentage = round(100 * up / total)
    return {"total": total, "UP": up, "DOWN": down, "ERROR": erreur, "disponibilite": pourcentage}


def bilan_par_machine(resultats):
    """Un bilan pour chaque machine : {nom_machine: bilan}."""
    par_machine = {}
    for r in resultats:
        par_machine.setdefault(r["machine"], []).append(r)
    return {nom: bilan(liste) for nom, liste in par_machine.items()}
