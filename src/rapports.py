"""F5 - Rapports : un CSV (supervision), un JSON (alertes + incidents), un résumé texte."""
# FONCTIONNALITÉ F5 : produire les 3 rapports du dossier out/ :
# supervision.csv, alertes_incidents.json et resume.txt.

# csv sert à écrire un fichier tableau (ouvrable dans Excel)
import csv
# os sert à créer le dossier de sortie
import os

# on réutilise l'écriture JSON
from src.fichiers import ecrire_json


def exporter_csv(resultats, chemin):
    # on crée le dossier de sortie s'il n'existe pas
    os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
    # on ouvre le fichier CSV en écriture (newline="" évite des lignes vides sous Windows)
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        # séparateur ";" pour qu'Excel en français l'ouvre directement en colonnes
        writer = csv.writer(f, delimiter=";")
        # 1re ligne : les titres des colonnes
        writer.writerow(["machine", "ip", "service", "port", "statut"])
        # puis une ligne par service contrôlé
        for r in resultats:
            # on écrit les 5 valeurs du service
            writer.writerow([r["machine"], r["ip"], r["service"], r["port"], r["statut"]])


def exporter_json(donnees, chemin):
    # on écrit toutes les alertes et tous les incidents dans un rapport JSON
    ecrire_json(donnees, chemin)


def resume(resultats, top_ip, donnees, anomalies):
    """Construit le résumé texte affiché en console et écrit dans resume.txt."""
    # on construit le résumé ligne par ligne, en commençant par le titre
    lignes = ["===== RÉSUMÉ ASSR SENTINEL ====="]

    # partie 1 : les services qui ne marchent pas
    lignes.append("Services indisponibles :")
    # on garde les services qui ne sont pas UP
    ko = [r for r in resultats if r["statut"] != "UP"]
    # pour chacun...
    for r in ko:
        # ... une ligne : machine, service, port et statut
        lignes.append(f"  - {r['machine']} {r['service']}:{r['port']} -> {r['statut']}")
    # s'il n'y en a aucun...
    if not ko:
        # ... on l'écrit
        lignes.append("  aucun")

    # partie 2 : les IP qui ont le plus d'échecs SSH
    lignes.append("IP suspectes (top 3 des échecs) :")
    # pour chaque IP du top 3...
    for ip, nombre in top_ip:
        # ... une ligne avec son nombre d'échecs
        lignes.append(f"  - {ip} : {nombre} échecs")
    # si aucune IP...
    if not top_ip:
        # ... on l'écrit
        lignes.append("  aucune")

    # partie 3 : les incidents pas encore résolus
    lignes.append("Incidents non résolus :")
    # on garde les incidents qui ne sont pas RESOLVED
    ouverts = [i for i in donnees["incidents"].values() if i["statut"] != "RESOLVED"]
    # pour chacun...
    for i in ouverts:
        # ... une ligne : identifiant, statut, gravité, description
        lignes.append(f"  - {i['id']} [{i['statut']}] {i['gravite']} : {i['description']}")
    # s'il n'y en a aucun...
    if not ouverts:
        # ... on l'écrit
        lignes.append("  aucun")

    # partie 4 : les anomalies (machines rejetées, scénarios ignorés, lignes cassées...)
    lignes.append("Anomalies :")
    # pour chaque anomalie...
    for a in anomalies:
        # ... une ligne
        lignes.append("  - " + a)
    # s'il n'y en a aucune...
    if not anomalies:
        # ... on l'écrit
        lignes.append("  aucune")
    # on colle toutes les lignes avec un retour à la ligne entre chacune
    return "\n".join(lignes)
