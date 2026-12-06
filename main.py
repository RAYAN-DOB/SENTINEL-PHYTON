"""ASSR Sentinel - menu principal.

    python main.py                       -> menu
    python main.py tout                  -> tout exécuter d'un coup
    python main.py --config autre.json   -> utiliser une autre configuration
"""
# FONCTIONNALITÉ : le menu. On tape un chiffre et il appelle le bon module.
# C'est le seul fichier qui affiche (print) et qui demande (input) : les modules
# de src/ ne font que calculer, ce qui permet de les tester facilement.

# argparse lit les options de la ligne de commande (--config, tout)
import argparse
# os sert à construire les chemins des rapports
import os
# sys sert à quitter avec un code d'erreur
import sys

# on importe nos 5 modules
from src import incidents, inventory, logs, rapports, supervision
# et la lecture de la configuration avec notre type d'erreur
from src.fichiers import ErreurFichier, charger_config

# tout ce que le programme garde en mémoire pendant qu'il tourne
etat = {"machines": [], "anomalies": [], "resultats": [], "evenements": []}


def option_inventaire(config):
    # MENU 1 : charger et vérifier l'inventaire (partie d'Ayman)
    # on charge les machines : les bonnes et les anomalies
    machines, anomalies = inventory.charger_inventaire(config["inventaire"])
    # on garde les machines valides en mémoire
    etat["machines"] = machines
    # on garde les anomalies pour le résumé
    etat["anomalies"] = anomalies
    # on affiche combien sont bonnes et combien sont rejetées
    print(f"\n{len(machines)} machine(s) valide(s), {len(anomalies)} rejetée(s)")
    # pour chaque machine rejetée...
    for a in anomalies:
        # ... on affiche la raison
        print("  [ANOMALIE]", a)
    # si aucune machine n'est valide...
    if not machines:
        # ... on le dit (sans planter)
        print("  Inventaire vide : rien à superviser.")
    # on affiche chaque machine valide
    for m in machines:
        # id, nom, IP et environnement
        print(f"  {m['id']}  {m['nom']}  {m['ip']}  {m['environnement']}")


def option_supervision(config):
    # MENU 2 : supervision simulée (partie d'Ayman)
    # si l'inventaire n'est pas encore chargé...
    if not etat["machines"]:
        # ... on le charge d'abord
        option_inventaire(config)
    # on calcule le statut de chaque service
    resultats, anomalies = supervision.superviser(etat["machines"], config["scenarios"])
    # on garde les résultats pour les rapports
    etat["resultats"] = resultats
    # on ajoute les scénarios ignorés aux anomalies
    etat["anomalies"] += anomalies
    # titre
    print("\nSupervision simulée :")
    # pour chaque scénario ignoré...
    for a in anomalies:
        # ... on affiche la raison
        print("  [ANOMALIE]", a)
    # pour chaque service...
    for r in resultats:
        # ... on affiche machine, service, port et statut
        print(f"  {r['machine']}  {r['service']}:{r['port']}  {r['statut']}")
    # pour chaque machine, on affiche son bilan
    for nom, b in supervision.bilan_par_machine(resultats).items():
        # nombre de UP, DOWN, ERROR et % de disponibilité
        print(f"  Bilan {nom} : {b['UP']} UP, {b['DOWN']} DOWN, {b['ERROR']} ERROR ({b['disponibilite']} %)")
    # le bilan de tous les services ensemble
    b = supervision.bilan(resultats)
    # on l'affiche (ex : 8 services, 50 %)
    print(f"  BILAN GLOBAL : {b['total']} services, disponibilité {b['disponibilite']} %")


def option_logs(config):
    # MENU 3 : analyse des journaux SSH (partie de Farhan)
    # on lit les fichiers de logs : événements triés par date + statistiques
    evenements, stats = logs.analyser_fichiers(config["logs"], config["annee_logs"])
    # on garde les événements pour le top 3 du résumé
    etat["evenements"] = evenements
    # titre
    print("\nAnalyse des logs SSH :")
    # pour chaque fichier de logs introuvable...
    for chemin in stats["introuvables"]:
        # ... message d'erreur, mais on continue avec les autres fichiers
        print("  [ERREUR] fichier introuvable :", chemin)
        # et on le note dans les anomalies
        etat["anomalies"].append("fichier de logs introuvable : " + chemin)
    # on affiche les compteurs : lignes, événements, lignes cassées, doublons
    print(f"  {stats['lignes']} lignes, {stats['evenements']} événements, "
          f"{stats['non_reconnues']} non reconnues, {stats['doublons']} doublons ignorés")
    # s'il y a des lignes cassées...
    if stats["non_reconnues"]:
        # ... on les signale dans les anomalies
        etat["anomalies"].append(f"{stats['non_reconnues']} ligne(s) de logs non reconnue(s)")
    # nombre d'échecs par IP
    print("  Échecs par IP :", logs.echecs_par(evenements, "ip"))
    # nombre d'échecs par compte
    print("  Échecs par compte :", logs.echecs_par(evenements, "compte"))
    # les 3 IP les plus suspectes
    print("  Top 3 IP :", logs.top3_ip(evenements))

    # on lit les seuils de R1 et R2 dans config.json
    r1, r2 = config["regles"]["R1"], config["regles"]["R2"]
    # on cherche les alertes R1 (trop d'échecs)
    alertes = logs.regle_r1(evenements, r1["seuil"], r1["minutes"])
    # on ajoute les alertes R2 (succès après échecs)
    alertes += logs.regle_r2(evenements, r2["seuil"], r2["minutes"])

    # on relit les alertes et incidents déjà sauvegardés
    donnees = incidents.charger(config["incidents"])
    # on ajoute seulement les alertes nouvelles (pas de doublon)
    nouvelles = incidents.ajouter_alertes(donnees, alertes)
    # on affiche le nombre d'alertes et de nouvelles (0 nouvelle au 2e lancement)
    print(f"  {len(alertes)} alerte(s) dont {nouvelles} nouvelle(s)")
    # pour chaque alerte...
    for a in alertes:
        # ... on l'affiche avec sa gravité
        print(f"  [{a['gravite']}] {a['id']} : {a['description']}")
        # les alertes CRITIQUES sans incident deviennent automatiquement des incidents
        if a["gravite"] == "CRITIQUE" and donnees["alertes"][a["id"]]["incident"] is None:
            # on crée l'incident et on affiche son numéro
            print("     -> incident créé :", incidents.creer_incident(donnees, a["id"]))
    # on sauvegarde tout dans le fichier JSON
    incidents.sauvegarder(donnees, config["incidents"])


def option_incidents(config):
    # MENU 4 : consulter et modifier les incidents (partie de Dheeran)
    # on relit les incidents sauvegardés
    donnees = incidents.charger(config["incidents"])
    # boucle du sous-menu, jusqu'au choix 0
    while True:
        # on affiche le sous-menu
        print("\n-- Incidents --  1. Lister   2. Voir   3. Changer statut   4. Alerte -> incident   0. Retour")
        # on lit le choix tapé (strip enlève les espaces)
        choix = input("Choix : ").strip()
        # si une action est refusée, on passe dans le "except" plus bas
        try:
            # 1 = lister les incidents
            if choix == "1":
                # pour chaque incident...
                for i in donnees["incidents"].values():
                    # ... id, statut, gravité, IP et date de modification
                    print(f"  {i['id']} [{i['statut']}] {i['gravite']} {i['ip']} (modifié {i['modification']})")
                # s'il n'y en a aucun...
                if not donnees["incidents"]:
                    # ... on le dit
                    print("  aucun incident")
            # 2 = voir le détail et l'historique d'un incident
            elif choix == "2":
                # on demande l'identifiant (upper : "inc-001" devient "INC-001")
                ident = input("Id de l'incident (ex : INC-001) : ").strip().upper()
                # incident inconnu...
                if ident not in donnees["incidents"]:
                    # ... refusé
                    raise ValueError("incident inconnu : " + ident)
                # on récupère l'incident
                i = donnees["incidents"][ident]
                # on affiche son id, son statut et sa description
                print(f"  {i['id']} {i['statut']} - {i['description']}")
                # puis chaque ligne de son historique
                for ligne in i["historique"]:
                    print("    ", ligne)
            # 3 = changer le statut d'un incident
            elif choix == "3":
                # on demande l'identifiant
                ident = input("Id de l'incident : ").strip().upper()
                # on demande le nouveau statut
                nouveau = input("Nouveau statut (IN_PROGRESS ou RESOLVED) : ").strip().upper()
                # on change le statut (refusé si on saute une étape)
                incidents.changer_statut(donnees, ident, nouveau)
                # on sauvegarde tout de suite
                incidents.sauvegarder(donnees, config["incidents"])
                # on confirme
                print("  OK, statut modifié")
            # 4 = transformer une alerte en incident à la main
            elif choix == "4":
                # on affiche les alertes qui n'ont pas encore d'incident
                for a in donnees["alertes"].values():
                    if a["incident"] is None:
                        print("  ", a["id"])
                # on demande laquelle transformer
                ident = input("Id de l'alerte : ").strip()
                # on crée l'incident et on affiche son numéro
                print("  Incident créé :", incidents.creer_incident(donnees, ident))
                # on sauvegarde
                incidents.sauvegarder(donnees, config["incidents"])
            # 0 = retour au menu principal
            elif choix == "0":
                return
            # tout autre choix
            else:
                print("  Choix invalide")
        # action refusée (incident inconnu, transition interdite...)
        except ValueError as e:
            # on affiche pourquoi, et le sous-menu continue
            print("  [REFUSÉ]", e)


def option_rapports(config):
    # MENU 5 : exporter les 3 rapports (partie de Dheeran)
    # le dossier de sortie (out)
    dossier = config["sortie"]
    # on relit les alertes et incidents
    donnees = incidents.charger(config["incidents"])
    # rapport 1 : la supervision en CSV
    rapports.exporter_csv(etat["resultats"], os.path.join(dossier, "supervision.csv"))
    # rapport 2 : les alertes et incidents en JSON
    rapports.exporter_json(donnees, os.path.join(dossier, "alertes_incidents.json"))
    # rapport 3 : le résumé texte
    texte = rapports.resume(etat["resultats"], logs.top3_ip(etat["evenements"]), donnees, etat["anomalies"])
    # on écrit le résumé dans resume.txt
    with open(os.path.join(dossier, "resume.txt"), "w", encoding="utf-8") as f:
        f.write(texte + "\n")
    # on affiche aussi le résumé à l'écran
    print("\n" + texte)
    # on dit où sont les rapports
    print(f"\nRapports écrits dans le dossier {dossier}/")


def menu(config):
    # LE MENU PRINCIPAL (partie de Rayan)
    # dictionnaire : chiffre tapé -> fonction à lancer
    options = {"1": option_inventaire, "2": option_supervision, "3": option_logs,
               "4": option_incidents, "5": option_rapports}
    # on recommence jusqu'à ce qu'on tape 0
    while True:
        # on affiche le menu
        print("\n===== ASSR SENTINEL =====")
        print("1. Charger et valider l'inventaire")
        print("2. Exécuter une supervision simulée")
        print("3. Analyser les journaux SSH")
        print("4. Consulter et mettre à jour les incidents")
        print("5. Exporter les rapports")
        print("0. Quitter")
        # on lit le choix
        choix = input("Choix : ").strip()
        # 0 = quitter
        if choix == "0":
            return
        # choix qui n'existe pas (ex : 9)...
        if choix not in options:
            # ... message, et on réaffiche le menu
            print("Choix invalide : tapez un chiffre entre 0 et 5")
            continue
        # on essaie de lancer l'option choisie
        try:
            # on appelle la fonction qui correspond au chiffre
            options[choix](config)
        # un fichier manque ou est cassé...
        except ErreurFichier as e:
            # ... on affiche l'erreur et le menu continue (pas de plantage)
            print("[ERREUR]", e)


def main():
    # POINT DE DÉPART DU PROGRAMME
    # on prépare la lecture des options de la ligne de commande
    parser = argparse.ArgumentParser(description="ASSR Sentinel")
    # --config permet de choisir un autre fichier de configuration
    parser.add_argument("--config", default="config.json", help="fichier de configuration")
    # "tout" lance tout d'un coup ; sans rien, on ouvre le menu
    parser.add_argument("action", nargs="?", default="menu", choices=["menu", "tout"])
    # on lit ce que l'utilisateur a tapé
    args = parser.parse_args()
    # on essaie ; en cas d'erreur de fichier, on passe dans le "except"
    try:
        # on charge et on vérifie la configuration
        config = charger_config(args.config)
        # "python main.py tout" : les 4 étapes à la suite
        if args.action == "tout":
            option_inventaire(config)
            option_supervision(config)
            option_logs(config)
            option_rapports(config)
        # sinon on ouvre le menu
        else:
            menu(config)
    # config introuvable ou cassée...
    except ErreurFichier as e:
        # ... message clair
        print("[ERREUR]", e)
        # code de sortie 2 (non nul) : le problème est visible
        sys.exit(2)
    # Ctrl+C ou fin de saisie...
    except (KeyboardInterrupt, EOFError):
        # ... on quitte proprement
        print("\nAu revoir")


# on lance main() seulement si on exécute ce fichier (pas si on l'importe dans les tests)
if __name__ == "__main__":
    main()
