"""
rapports.py — F5 : rapports.

Trois rapports, écrits dans le dossier de sortie (out/ par défaut) :
- supervision.csv        : un service par ligne (séparateur « ; » pour Excel en français)
- alertes_incidents.json : toutes les alertes et tous les incidents
- resume.txt             : le résumé affiché en console
"""

# COMMENT LIRE CE FICHIER :
# Ce module ne calcule rien de nouveau : il reprend les résultats des autres modules
# (supervision, journaux, alertes, incidents) et les met en forme dans des fichiers.
# Une fonction par rapport : exporter_supervision_csv() pour le CSV, exporter_alertes_incidents_json()
# pour le JSON, et construire_resume() + exporter_resume_txt() pour le résumé texte.
# construire_resume() est la plus longue : elle assemble le résumé en 4 parties, ligne par ligne.

# Module standard pour écrire des fichiers CSV (tableur) correctement.
import csv
# Path : manipulation des chemins de fichiers.
from pathlib import Path

# Le « . » veut dire « dans le même dossier (package src) » : on réutilise le module incidents.
from .incidents import lister_alertes, lister_incidents
# On réutilise l'écriture JSON sécurisée et l'horodatage définis dans outils.py.
from .outils import ecrire_json, maintenant

# Ordre et nom des colonnes du CSV ; défini une seule fois en haut pour être facile à modifier.
COLONNES_SUPERVISION = ["machine", "nom", "ip", "environnement", "service", "port",
                        "statut", "date_resultat", "message"]  # Suite de la liste (sur 2 lignes).


# Rapport 1 : le tableau de supervision, ouvrable directement dans Excel.
def exporter_supervision_csv(supervision, chemin):
    """Écrit le bilan de supervision dans un fichier CSV."""
    chemin = Path(chemin)  # Conversion en objet Path.
    chemin.parent.mkdir(parents=True, exist_ok=True)  # Crée le dossier out/ s'il n'existe pas.
    # « utf-8-sig » ajoute un BOM au début du fichier : sans lui, Excel affiche mal les accents.
    # newline="" est demandé par le module csv : sinon, sous Windows, on aurait une ligne vide
    # entre chaque ligne du tableau.
    with open(chemin, "w", encoding="utf-8-sig", newline="") as fichier:
        # DictWriter écrit des dictionnaires : chaque clé va dans la colonne du même nom.
        # delimiter=";" car l'Excel français utilise le point-virgule (la virgule sert aux décimales).
        ecrivain = csv.DictWriter(fichier, fieldnames=COLONNES_SUPERVISION, delimiter=";")
        ecrivain.writeheader()  # Première ligne : les noms des colonnes.
        for ligne in supervision["lignes"]:  # Une ligne du CSV par service testé.
            # Dictionnaire en compréhension : on ne garde que les clés des colonnes prévues,
            # dans le bon ordre (le dictionnaire d'origine peut contenir d'autres infos).
            ecrivain.writerow({c: ligne[c] for c in COLONNES_SUPERVISION})
    return chemin  # On renvoie le chemin pour que main.py puisse l'afficher.


# Rapport 2 : un fichier JSON avec toutes les alertes et tous les incidents.
def exporter_alertes_incidents_json(base, chemin):
    """Écrit un rapport JSON des alertes et des incidents."""
    incidents = lister_incidents(base)  # Liste de tous les incidents enregistrés.
    # Dictionnaire en compréhension : pour chaque statut, on compte les incidents qui l'ont.
    # sum(1 for ...) ajoute 1 à chaque incident qui correspond : c'est un compteur.
    par_statut = {statut: sum(1 for i in incidents if i["statut"] == statut)
                  for statut in ("OPEN", "IN_PROGRESS", "RESOLVED")}  # Les 3 statuts possibles.
    # Le contenu du rapport, sous forme de dictionnaire (deviendra un objet JSON).
    rapport = {
        "date_rapport": maintenant(),  # Date et heure de génération du rapport.
        "nb_alertes": len(base["alertes"]),  # Nombre total d'alertes.
        "nb_incidents": len(incidents),  # Nombre total d'incidents.
        "incidents_par_statut": par_statut,  # Le comptage par statut calculé juste au-dessus.
        "alertes": lister_alertes(base),  # Le détail de toutes les alertes.
        "incidents": incidents,  # Le détail de tous les incidents.
    }
    ecrire_json(chemin, rapport)  # Écriture sécurisée (fichier .tmp puis remplacement).
    return Path(chemin)  # On renvoie le chemin du fichier créé.


# Rapport 3 (partie texte) : on fabrique le résumé, sans l'écrire tout de suite.
# On le sépare de l'écriture pour pouvoir aussi l'afficher dans la console.
def construire_resume(etat):
    """Construit le résumé texte demandé :
    services indisponibles, IP suspectes, incidents ouverts, anomalies.
    """
    # On accumule les lignes dans une liste, puis on les collera à la fin avec des retours à la ligne.
    lignes = [f"=== RÉSUMÉ ASSR SENTINEL — {maintenant()} ===", ""]  # Titre + ligne vide.

    # 1) Services indisponibles
    supervision = etat.get("supervision")  # .get() renvoie None si la supervision n'a pas été lancée.
    lignes.append("[Services indisponibles]")  # Titre de la partie.
    if supervision is None:  # Pas de résultats de supervision disponibles.
        lignes.append("  (supervision non exécutée)")
    else:
        g = supervision["global"]  # Raccourci vers les chiffres globaux (UP, DOWN, ERROR, total...).
        # Une seule ligne de bilan, écrite sur deux lignes de code (deux f-strings collées).
        lignes.append(f"  Bilan global : {g['UP']} UP, {g['DOWN']} DOWN, {g['ERROR']} ERROR "
                      f"sur {g['total']} services — disponibilité {g['disponibilite']} %")
        # Liste en compréhension : on garde seulement les services qui ne sont pas UP.
        indisponibles = [l for l in supervision["lignes"] if l["statut"] != "UP"]
        for l in indisponibles:  # Une ligne de détail par service en panne.
            # rstrip() enlève l'espace en trop à la fin quand le message est vide.
            lignes.append(f"  - {l['machine']} ({l['ip']}) {l['service']}/{l['port']} : {l['statut']} {l['message']}".rstrip())
        if not indisponibles:  # Liste vide = tout fonctionne.
            lignes.append("  Aucun service indisponible.")
    lignes.append("")  # Ligne vide pour séparer les parties.

    # 2) IP suspectes
    base = etat["base"]  # La base des alertes et incidents (toujours présente).
    lignes.append("[IP suspectes]")  # Titre de la partie.
    stats = etat.get("stats_logs")  # Statistiques des journaux, si l'analyse a été faite.
    if stats:  # Vrai seulement si stats existe et n'est pas vide.
        # On fabrique « IP (nb échecs) » pour chaque IP du top 3, séparées par des virgules ;
        # si le top 3 est vide, join() donne "" et « or » prend alors « aucun échec ».
        top = ", ".join(f"{ip} ({nb} échecs)" for ip, nb in stats["top3_ip"]) or "aucun échec"
        lignes.append(f"  Top 3 des IP en échec : {top}")
    # Ensemble en compréhension { } : supprime automatiquement les doublons d'IP, puis sorted() trie.
    ip_alertes = sorted({a["ip"] for a in base["alertes"].values()})
    # Expression conditionnelle : la liste des IP s'il y en a, sinon le mot « aucune ».
    lignes.append(f"  IP ayant déclenché une alerte : {', '.join(ip_alertes) if ip_alertes else 'aucune'}")
    lignes.append("")  # Ligne vide de séparation.

    # 3) Incidents ouverts (OPEN + IN_PROGRESS)
    # Un incident est « ouvert » tant qu'il n'est pas RESOLVED.
    ouverts = [i for i in lister_incidents(base) if i["statut"] != "RESOLVED"]
    lignes.append(f"[Incidents ouverts : {len(ouverts)}]")  # Titre avec le nombre d'incidents.
    for i in ouverts:  # Une ligne de détail par incident ouvert.
        lignes.append(f"  - {i['id']} [{i['statut']}] {i['gravite']} {i['regle']} {i['ip']} — {i['description']}")
    # Nombre d'alertes qui n'ont pas encore donné lieu à un incident (à traiter par l'analyste).
    sans_incident = len(lister_alertes(base, sans_incident_seulement=True))
    if sans_incident:  # Vrai si le nombre est différent de 0.
        lignes.append(f"  ({sans_incident} alerte(s) pas encore convertie(s) en incident)")
    lignes.append("")  # Ligne vide de séparation.

    # 4) Anomalies
    lignes.append("[Anomalies détectées]")  # Titre de la partie.
    nb_anomalies = 0  # Compteur pour savoir à la fin s'il y a eu au moins une anomalie.
    for anomalie in etat.get("anomalies_inventaire", []):  # [] par défaut si la clé n'existe pas.
        nb_anomalies += 1  # Une anomalie de plus.
        # '; '.join() regroupe toutes les erreurs de l'enregistrement sur une seule ligne.
        lignes.append(f"  - Inventaire, enregistrement {anomalie['enregistrement']} (id {anomalie['id']}) : {'; '.join(anomalie['erreurs'])}")
    # On met bout à bout (+) les anomalies des scénarios et celles de la supervision
    # (seulement si la supervision a tourné, sinon une liste vide).
    for anomalie in etat.get("anomalies_scenarios", []) + (supervision["anomalies"] if supervision else []):
        nb_anomalies += 1  # Une anomalie de plus.
        lignes.append(f"  - Scénarios : {'; '.join(anomalie['erreurs'])}")
    lecture = etat.get("lecture_logs")  # Bilan de la lecture des journaux, s'il existe.
    if lecture:  # On ne traite cette partie que si les journaux ont été lus.
        if lecture["lignes_non_reconnues"]:  # Des lignes de journal n'ont pas pu être comprises.
            nb_anomalies += 1  # Compté comme une seule anomalie.
            lignes.append(f"  - Journaux : {lecture['lignes_non_reconnues']} ligne(s) non reconnue(s) "
                          f"sur {lecture['lignes_total']}")  # Suite du même message.
        for chemin in lecture["fichiers_introuvables"]:  # Chaque journal absent du disque.
            nb_anomalies += 1  # Une anomalie par fichier manquant.
            lignes.append(f"  - Journaux : fichier introuvable {chemin}")
    if nb_anomalies == 0:  # Aucune anomalie trouvée dans les trois sources.
        lignes.append("  Aucune anomalie.")
    return "\n".join(lignes)  # On colle toutes les lignes avec un retour à la ligne entre chacune.


# Rapport 3 (fichier) : on enregistre le résumé construit au-dessus dans resume.txt.
def exporter_resume_txt(texte, chemin):
    """Écrit le résumé dans un fichier texte."""
    chemin = Path(chemin)  # Conversion en objet Path.
    chemin.parent.mkdir(parents=True, exist_ok=True)  # Crée le dossier de sortie si besoin.
    # write_text() ouvre, écrit et ferme le fichier en une seule instruction ;
    # on ajoute "\n" pour que le fichier se termine proprement par un retour à la ligne.
    chemin.write_text(texte + "\n", encoding="utf-8")
    return chemin  # On renvoie le chemin du fichier créé.
