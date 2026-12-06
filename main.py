"""ASSR Sentinel - menu principal.

    python main.py                       -> menu
    python main.py tout                  -> tout exécuter d'un coup
    python main.py --config autre.json   -> utiliser une autre configuration
"""
import argparse
import os
import sys

from src import incidents, inventory, logs, rapports, supervision
from src.fichiers import ErreurFichier, charger_config

# Le menu : on tape un chiffre et il appelle le bon module de src/.
# Seul ce fichier affiche et demande ; les modules ne font que calculer.

# Tout ce que le programme garde en mémoire pendant qu'il tourne
etat = {"machines": [], "anomalies": [], "resultats": [], "evenements": []}


def option_inventaire(config):
    # MENU 1 : charger et vérifier l'inventaire
    machines, anomalies = inventory.charger_inventaire(config["inventaire"])
    etat["machines"] = machines
    etat["anomalies"] = anomalies
    print(f"\n{len(machines)} machine(s) valide(s), {len(anomalies)} rejetée(s)")
    for a in anomalies:
        print("  [ANOMALIE]", a)
    if not machines:
        print("  Inventaire vide : rien à superviser.")
    for m in machines:
        print(f"  {m['id']}  {m['nom']}  {m['ip']}  {m['environnement']}")


def option_supervision(config):
    # MENU 2 : supervision simulée (charge l'inventaire si besoin)
    if not etat["machines"]:
        option_inventaire(config)
    resultats, anomalies = supervision.superviser(etat["machines"], config["scenarios"])
    etat["resultats"] = resultats
    etat["anomalies"] += anomalies
    print("\nSupervision simulée :")
    for a in anomalies:
        print("  [ANOMALIE]", a)
    for r in resultats:
        print(f"  {r['machine']}  {r['service']}:{r['port']}  {r['statut']}")
    for nom, b in supervision.bilan_par_machine(resultats).items():
        print(f"  Bilan {nom} : {b['UP']} UP, {b['DOWN']} DOWN, {b['ERROR']} ERROR ({b['disponibilite']} %)")
    b = supervision.bilan(resultats)
    print(f"  BILAN GLOBAL : {b['total']} services, disponibilité {b['disponibilite']} %")


def option_logs(config):
    # MENU 3 : lire les logs, appliquer R1 et R2, enregistrer les nouvelles alertes
    evenements, stats = logs.analyser_fichiers(config["logs"], config["annee_logs"])
    etat["evenements"] = evenements
    print("\nAnalyse des logs SSH :")
    for chemin in stats["introuvables"]:
        print("  [ERREUR] fichier introuvable :", chemin)
        etat["anomalies"].append("fichier de logs introuvable : " + chemin)
    print(f"  {stats['lignes']} lignes, {stats['evenements']} événements, "
          f"{stats['non_reconnues']} non reconnues, {stats['doublons']} doublons ignorés")
    if stats["non_reconnues"]:
        etat["anomalies"].append(f"{stats['non_reconnues']} ligne(s) de logs non reconnue(s)")
    print("  Échecs par IP :", logs.echecs_par(evenements, "ip"))
    print("  Échecs par compte :", logs.echecs_par(evenements, "compte"))
    print("  Top 3 IP :", logs.top3_ip(evenements))

    # les seuils viennent de config.json
    r1, r2 = config["regles"]["R1"], config["regles"]["R2"]
    alertes = logs.regle_r1(evenements, r1["seuil"], r1["minutes"])
    alertes += logs.regle_r2(evenements, r2["seuil"], r2["minutes"])

    donnees = incidents.charger(config["incidents"])
    nouvelles = incidents.ajouter_alertes(donnees, alertes)
    print(f"  {len(alertes)} alerte(s) dont {nouvelles} nouvelle(s)")
    for a in alertes:
        print(f"  [{a['gravite']}] {a['id']} : {a['description']}")
        # les alertes CRITIQUES deviennent automatiquement des incidents
        if a["gravite"] == "CRITIQUE" and donnees["alertes"][a["id"]]["incident"] is None:
            print("     -> incident créé :", incidents.creer_incident(donnees, a["id"]))
    incidents.sauvegarder(donnees, config["incidents"])


def option_incidents(config):
    # MENU 4 : lister, voir, changer le statut, transformer une alerte en incident
    donnees = incidents.charger(config["incidents"])
    while True:
        print("\n-- Incidents --  1. Lister   2. Voir   3. Changer statut   4. Alerte -> incident   0. Retour")
        choix = input("Choix : ").strip()
        try:
            if choix == "1":
                for i in donnees["incidents"].values():
                    print(f"  {i['id']} [{i['statut']}] {i['gravite']} {i['ip']} (modifié {i['modification']})")
                if not donnees["incidents"]:
                    print("  aucun incident")
            elif choix == "2":
                ident = input("Id de l'incident (ex : INC-001) : ").strip().upper()
                if ident not in donnees["incidents"]:
                    raise ValueError("incident inconnu : " + ident)
                i = donnees["incidents"][ident]
                print(f"  {i['id']} {i['statut']} - {i['description']}")
                for ligne in i["historique"]:
                    print("    ", ligne)
            elif choix == "3":
                ident = input("Id de l'incident : ").strip().upper()
                nouveau = input("Nouveau statut (IN_PROGRESS ou RESOLVED) : ").strip().upper()
                incidents.changer_statut(donnees, ident, nouveau)
                incidents.sauvegarder(donnees, config["incidents"])
                print("  OK, statut modifié")
            elif choix == "4":
                for a in donnees["alertes"].values():
                    if a["incident"] is None:
                        print("  ", a["id"])
                ident = input("Id de l'alerte : ").strip()
                print("  Incident créé :", incidents.creer_incident(donnees, ident))
                incidents.sauvegarder(donnees, config["incidents"])
            elif choix == "0":
                return
            else:
                print("  Choix invalide")
        # action interdite (incident inconnu, saut d'étape) : refusée, on continue
        except ValueError as e:
            print("  [REFUSÉ]", e)


def option_rapports(config):
    # MENU 5 : écrire les 3 rapports dans out/
    dossier = config["sortie"]
    donnees = incidents.charger(config["incidents"])
    rapports.exporter_csv(etat["resultats"], os.path.join(dossier, "supervision.csv"))
    rapports.exporter_json(donnees, os.path.join(dossier, "alertes_incidents.json"))
    texte = rapports.resume(etat["resultats"], logs.top3_ip(etat["evenements"]), donnees, etat["anomalies"])
    with open(os.path.join(dossier, "resume.txt"), "w", encoding="utf-8") as f:
        f.write(texte + "\n")
    print("\n" + texte)
    print(f"\nRapports écrits dans le dossier {dossier}/")


def menu(config):
    # chiffre tapé -> fonction à lancer
    options = {"1": option_inventaire, "2": option_supervision, "3": option_logs,
               "4": option_incidents, "5": option_rapports}
    while True:
        print("\n===== ASSR SENTINEL =====")
        print("1. Charger et valider l'inventaire")
        print("2. Exécuter une supervision simulée")
        print("3. Analyser les journaux SSH")
        print("4. Consulter et mettre à jour les incidents")
        print("5. Exporter les rapports")
        print("0. Quitter")
        choix = input("Choix : ").strip()
        if choix == "0":
            return
        if choix not in options:
            print("Choix invalide : tapez un chiffre entre 0 et 5")
            continue
        try:
            options[choix](config)
        # fichier manquant ou cassé : message, et le menu continue
        except ErreurFichier as e:
            print("[ERREUR]", e)


def main():
    # options : --config pour une autre configuration, "tout" pour tout lancer
    parser = argparse.ArgumentParser(description="ASSR Sentinel")
    parser.add_argument("--config", default="config.json", help="fichier de configuration")
    parser.add_argument("action", nargs="?", default="menu", choices=["menu", "tout"])
    args = parser.parse_args()
    try:
        config = charger_config(args.config)
        if args.action == "tout":
            option_inventaire(config)
            option_supervision(config)
            option_logs(config)
            option_rapports(config)
        else:
            menu(config)
    except ErreurFichier as e:
        print("[ERREUR]", e)
        sys.exit(2)          # code de sortie non nul : le problème est visible
    except (KeyboardInterrupt, EOFError):
        print("\nAu revoir")


if __name__ == "__main__":
    main()
