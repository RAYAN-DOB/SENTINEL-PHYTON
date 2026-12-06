"""F5 - Rapports : un CSV (supervision), un JSON (alertes + incidents), un résumé texte."""
import csv
import os

from src.fichiers import ecrire_json


def exporter_csv(resultats, chemin):
    os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        # ";" pour qu'Excel en français ouvre le fichier en colonnes
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["machine", "ip", "service", "port", "statut"])
        for r in resultats:
            writer.writerow([r["machine"], r["ip"], r["service"], r["port"], r["statut"]])


def exporter_json(donnees, chemin):
    ecrire_json(donnees, chemin)


def resume(resultats, top_ip, donnees, anomalies):
    """Construit le résumé texte affiché en console et écrit dans resume.txt."""
    lignes = ["===== RÉSUMÉ ASSR SENTINEL ====="]

    # 4 parties : services KO, IP suspectes, incidents ouverts, anomalies
    lignes.append("Services indisponibles :")
    ko = [r for r in resultats if r["statut"] != "UP"]
    for r in ko:
        lignes.append(f"  - {r['machine']} {r['service']}:{r['port']} -> {r['statut']}")
    if not ko:
        lignes.append("  aucun")

    lignes.append("IP suspectes (top 3 des échecs) :")
    for ip, nombre in top_ip:
        lignes.append(f"  - {ip} : {nombre} échecs")
    if not top_ip:
        lignes.append("  aucune")

    lignes.append("Incidents non résolus :")
    ouverts = [i for i in donnees["incidents"].values() if i["statut"] != "RESOLVED"]
    for i in ouverts:
        lignes.append(f"  - {i['id']} [{i['statut']}] {i['gravite']} : {i['description']}")
    if not ouverts:
        lignes.append("  aucun")

    lignes.append("Anomalies :")
    for a in anomalies:
        lignes.append("  - " + a)
    if not anomalies:
        lignes.append("  aucune")
    return "\n".join(lignes)
