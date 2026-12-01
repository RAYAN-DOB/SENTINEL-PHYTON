"""
main.py — F6 : point d'entrée et menu en console d'ASSR Sentinel.

Lancement :
    python main.py                       → menu interactif
    python main.py --config autre.json   → autre configuration
    python main.py --auto                → tout enchaîner sans menu (pratique pour la démo)
    python main.py --help                → toutes les options

Codes de sortie :
    0 = tout s'est bien passé
    1 = erreur de données (fichier introuvable, JSON invalide, configuration incorrecte)
"""

# COMMENT LIRE CE FICHIER :
# 1) Au lancement, on lit les options de la ligne de commande et le fichier config.json (partie "Démarrage").
# 2) Toutes les données chargées sont rangées dans un seul dictionnaire appelé « état » (etat),
#    qu'on passe à chaque fonction : c'est la mémoire commune du programme.
# 3) Chaque entrée du menu correspond à une fonction action_xxx (inventaire, supervision, journaux...).
# 4) Ce fichier ne fait presque pas de calcul : il appelle les modules du dossier src/ et affiche les résultats.
# 5) Tout en bas, main() choisit entre le menu interactif et le mode --auto, et renvoie un code de sortie.

# argparse : module standard qui lit les options tapées après "python main.py" (ex : --auto).
import argparse
# logging : module standard pour écrire un journal (fichier .log) des actions du programme.
import logging
# sys : accès au système (sortie d'erreur stderr, code de sortie du programme).
import sys
# Path : représente un chemin de fichier/dossier et marche pareil sous Windows et Linux.
from pathlib import Path

# On importe nos propres modules (dans le dossier src/) : chacun gère une partie du projet.
from src import incidents, inventory, logs, rapports, supervision
# Nos deux types d'erreurs personnalisées + la fonction qui lit config.json.
from src.outils import ErreurDonnees, ErreurMetier, charger_config

# Dossier où se trouve main.py : __file__ = ce fichier, resolve() = chemin complet, parent = son dossier.
# Ça permet de trouver config.json même si on lance le programme depuis un autre dossier.
DOSSIER_PROJET = Path(__file__).resolve().parent
# On récupère un « journaliseur » nommé "sentinel" : journal.info(...) écrira une ligne dans le fichier log.
journal = logging.getLogger("sentinel")


# ---------------------------------------------------------------------------
# Démarrage : arguments, configuration, état
# ---------------------------------------------------------------------------

# arguments=None : par défaut on lit la vraie ligne de commande ; les tests peuvent passer une liste.
def lire_arguments(arguments=None):
    """Lit les options de la ligne de commande (elles remplacent celles de config.json)."""
    # On crée l'analyseur d'options ; la description s'affiche avec --help.
    parseur = argparse.ArgumentParser(description="ASSR Sentinel — supervision, journaux SSH et incidents")
    # --config : chemin du fichier de configuration ; par défaut config.json à côté de main.py.
    parseur.add_argument("--config", default=str(DOSSIER_PROJET / "config.json"), help="fichier de configuration JSON")
    # Les options suivantes n'ont pas de valeur par défaut : si on ne les donne pas, elles valent None.
    parseur.add_argument("--inventaire", help="fichier d'inventaire (JSON ou CSV)")  # autre inventaire
    parseur.add_argument("--scenarios", help="fichier de scénarios de supervision (JSON)")  # autres scénarios
    # nargs="+" : on peut donner un ou plusieurs fichiers à la suite, on récupère alors une liste.
    parseur.add_argument("--journaux", nargs="+", help="un ou plusieurs fichiers de journaux SSH")
    parseur.add_argument("--incidents", help="fichier de sauvegarde des incidents (JSON)")  # autre sauvegarde
    parseur.add_argument("--sortie", help="dossier où écrire les rapports")  # autre dossier de sortie
    # action="store_true" : c'est un interrupteur, --auto présent = True, absent = False.
    parseur.add_argument("--auto", action="store_true", help="tout exécuter sans menu puis exporter les rapports")
    # On analyse les options et on renvoie un objet : args.config, args.auto, etc.
    return parseur.parse_args(arguments)


def preparer_etat(args):
    """Charge la configuration, applique les options et recharge les incidents sauvegardés."""
    # On lit config.json (le module outils vérifie aussi qu'il est correct, sinon ErreurDonnees).
    config = charger_config(args.config)
    # Raccourci vers la partie "fichiers" de la configuration (c'est le même dictionnaire, pas une copie).
    fichiers = config["fichiers"]
    # Si une option a été donnée en ligne de commande, elle remplace la valeur de config.json.
    if args.inventaire:  # None (option absente) compte comme faux, donc on ne remplace rien
        fichiers["inventaire"] = args.inventaire  # on remplace le chemin de l'inventaire
    if args.scenarios:  # même principe pour les scénarios
        fichiers["scenarios"] = args.scenarios
    if args.journaux:  # même principe pour la liste des journaux SSH
        fichiers["journaux"] = args.journaux
    if args.incidents:  # même principe pour le fichier des incidents
        fichiers["incidents"] = args.incidents
    if args.sortie:  # même principe pour le dossier des rapports
        fichiers["dossier_sortie"] = args.sortie

    # On recharge les alertes/incidents déjà sauvegardés ; la fonction renvoie deux valeurs à la fois.
    base, avertissement = incidents.charger_base(fichiers["incidents"])
    # S'il y a eu un souci (fichier abîmé par exemple), on prévient l'utilisateur sans arrêter le programme.
    if avertissement:
        # f-string : le f devant les guillemets permet d'insérer une variable entre accolades { }.
        print(f"⚠ {avertissement}")

    # L'« état » contient tout ce que le programme a chargé ou calculé.
    # None veut dire « pas encore chargé » ; les listes vides = aucune anomalie pour l'instant.
    return {
        "config": config,  # la configuration complète
        "machines": None,  # rempli par l'action 1 (inventaire)
        "anomalies_inventaire": [],  # lignes d'inventaire rejetées
        "anomalies_scenarios": [],  # lignes de scénarios rejetées
        "supervision": None,  # rempli par l'action 2 (bilan de supervision)
        "lecture_logs": None,  # rempli par l'action 3 (compteurs de lecture des journaux)
        "stats_logs": None,  # rempli par l'action 3 (statistiques des journaux)
        "base": base,  # alertes et incidents (chargés depuis le fichier de sauvegarde)
    }


def configurer_journalisation(dossier_sortie):
    """Les actions importantes sont aussi notées dans out/sentinel.log."""
    # On crée le dossier de sortie : parents=True crée aussi les dossiers parents, exist_ok=True évite
    # une erreur s'il existe déjà.
    Path(dossier_sortie).mkdir(parents=True, exist_ok=True)
    # On règle le journal une fois pour tout le programme.
    logging.basicConfig(
        filename=Path(dossier_sortie) / "sentinel.log",  # le / de Path assemble dossier + nom de fichier
        level=logging.INFO,  # on garde les messages de niveau INFO et plus graves (WARNING, ERROR)
        format="%(asctime)s %(levelname)s %(message)s",  # chaque ligne : date, niveau, message
        encoding="utf-8",  # pour que les accents s'écrivent correctement dans le fichier
    )


def sauvegarder(etat):
    """Sauvegarde la base d'incidents après chaque modification."""
    # On écrit la base dans le fichier JSON indiqué par la configuration, pour ne rien perdre si on quitte.
    incidents.sauvegarder_base(etat["base"], etat["config"]["fichiers"]["incidents"])


def demander(question):
    """input() qui ne plante pas si l'utilisateur fait Ctrl+D / Ctrl+Z."""
    # try/except : on « essaie » le code, et si une erreur précise arrive on la gère au lieu de planter.
    try:
        # input() affiche la question et attend la saisie ; strip() enlève les espaces et le retour à la ligne.
        return input(question).strip()
    # EOFError arrive quand l'entrée est fermée (Ctrl+D sous Linux, Ctrl+Z sous Windows).
    except EOFError:
        # On renvoie "0", qui veut dire « Quitter / Retour » dans les menus : le programme s'arrête proprement.
        return "0"


# ---------------------------------------------------------------------------
# Actions (une par entrée du menu)
# ---------------------------------------------------------------------------

# interactif=True : on pose des questions ; en mode --auto on passe False pour ne rien demander.
def action_inventaire(etat, interactif=True):
    """1. Charger et valider l'inventaire."""
    # Chemin du fichier d'inventaire, lu dans la configuration.
    chemin = etat["config"]["fichiers"]["inventaire"]
    # Le module inventory lit le fichier et sépare les machines valides des enregistrements rejetés.
    machines, anomalies = inventory.charger_inventaire(chemin)
    # On range les deux résultats dans l'état (affectation multiple sur une seule ligne).
    etat["machines"], etat["anomalies_inventaire"] = machines, anomalies
    # On note l'action dans le fichier log ; %s et %d sont remplacés par le texte et les nombres donnés après.
    journal.info("Inventaire %s : %d machines valides, %d anomalies", chemin, len(machines), len(anomalies))

    # \n = saut de ligne, pour aérer l'affichage.
    print(f"\nInventaire : {chemin}")
    # len() donne le nombre d'éléments d'une liste.
    print(f"  {len(machines)} machine(s) valide(s), {len(anomalies)} enregistrement(s) rejeté(s)")
    # « not machines » est vrai si la liste est vide.
    if not machines:
        print("  Inventaire vide : aucune machine à superviser.")  # message clair au lieu d'un tableau vide
    # On affiche le tableau des machines (fonction définie juste en dessous).
    afficher_machines(machines)
    # S'il y a des anomalies, on les détaille pour que l'administrateur puisse corriger le fichier.
    if anomalies:
        print("\n  Anomalies :")  # titre de la liste
        for a in anomalies:  # pour chaque enregistrement rejeté
            # '; '.join(...) colle toutes les erreurs de la liste en une seule phrase séparée par « ; ».
            print(f"   - enregistrement {a['enregistrement']} (id {a['id']}) : {'; '.join(a['erreurs'])}")

    # On propose le filtre seulement en mode interactif et s'il y a des machines à filtrer.
    if interactif and machines:
        # .lower() met la réponse en minuscules pour accepter « Production » comme « production ».
        choix = demander("\nFiltrer par environnement ? (production / test / Entrée = non) : ").lower()
        # Une chaîne vide (l'utilisateur a juste appuyé sur Entrée) compte comme faux : pas de filtre.
        if choix:
            # On vérifie que l'environnement fait partie de la liste autorisée définie dans inventory.
            if choix not in inventory.ENVIRONNEMENTS:
                print("  Environnement inconnu : choisir production ou test.")  # on explique l'erreur
            else:  # environnement valide
                # On garde seulement les machines de cet environnement.
                filtrees = inventory.filtrer_par_environnement(machines, choix)
                print(f"\n  {len(filtrees)} machine(s) en {choix} :")  # nombre de machines gardées
                afficher_machines(filtrees)  # puis leur tableau


def afficher_machines(machines):
    # On affiche une ligne par machine.
    for m in machines:
        # On construit le texte « ssh/22, http/80 » ; si la machine n'a aucun service, la chaîne est vide,
        # donc « or » prend la valeur de droite : "aucun service".
        services = ", ".join(f"{s['nom']}/{s['port']}" for s in m["services"]) or "aucun service"
        # :<12 aligne le texte à gauche sur 12 caractères : ça forme des colonnes bien alignées.
        print(f"   {m['id']:<12} {m['nom']:<12} {m['ip']:<15} {m['environnement']:<10} {services}")


def assurer_inventaire(etat):
    """Charge l'inventaire automatiquement s'il ne l'a pas encore été."""
    # None = l'inventaire n'a jamais été chargé (une liste vide voudrait dire « chargé mais vide »).
    if etat["machines"] is None:
        # On le charge sans poser de question, pour que la supervision ait des machines à tester.
        action_inventaire(etat, interactif=False)


def action_supervision(etat):
    """2. Exécuter une supervision simulée."""
    # La supervision a besoin des machines : on charge l'inventaire si l'utilisateur ne l'a pas fait.
    assurer_inventaire(etat)
    # Chemin du fichier de scénarios (les résultats simulés des tests de services).
    chemin = etat["config"]["fichiers"]["scenarios"]
    # On lit les scénarios : résultats valides d'un côté, lignes incorrectes de l'autre.
    resultats, anomalies = supervision.charger_scenarios(chemin)
    # On garde les anomalies dans l'état pour le résumé et les rapports.
    etat["anomalies_scenarios"] = anomalies
    # On croise machines et résultats pour calculer les UP/DOWN/ERROR et la disponibilité.
    bilan = supervision.superviser(etat["machines"], resultats)
    # On mémorise le bilan dans l'état (il servira à l'export CSV).
    etat["supervision"] = bilan
    # On note le bilan global dans le fichier log.
    journal.info("Supervision %s : %s", chemin, bilan["global"])

    # Affichage du tableau : en-tête puis une ligne par machine.
    print(f"\nScénario : {chemin}")
    # :>3 aligne à droite sur 3 caractères (pratique pour des nombres en colonne).
    print(f"  {'MACHINE':<12} {'UP':>3} {'DOWN':>5} {'ERROR':>6}  DISPO")
    # .items() parcourt un dictionnaire en donnant la clé (identifiant) et la valeur (compteurs) ensemble.
    for ident, b in bilan["par_machine"].items():
        print(f"  {ident:<12} {b['UP']:>3} {b['DOWN']:>5} {b['ERROR']:>6}  {b['disponibilite']} %")  # une machine
    # g = raccourci vers le total de toutes les machines.
    g = bilan["global"]
    print(f"  {'TOTAL':<12} {g['UP']:>3} {g['DOWN']:>5} {g['ERROR']:>6}  {g['disponibilite']} %")  # ligne total
    # On détaille ensuite seulement les services en panne (tout ce qui n'est pas UP).
    for l in bilan["lignes"]:
        if l["statut"] != "UP":  # != veut dire « différent de »
            # rstrip() enlève l'espace en trop à la fin quand le message est vide.
            print(f"   ✗ {l['machine']} {l['service']}/{l['port']} : {l['statut']} {l['message']}".rstrip())
    # Le + met bout à bout les deux listes d'anomalies (lecture des scénarios + supervision).
    for a in anomalies + bilan["anomalies"]:
        print(f"   ⚠ {'; '.join(a['erreurs'])}")  # chaque anomalie sur une ligne


def action_logs(etat):
    """3. Analyser les journaux SSH."""
    # Raccourci vers la configuration pour écrire moins long ensuite.
    config = etat["config"]
    # Liste des fichiers de journaux SSH à lire.
    chemins = config["fichiers"]["journaux"]
    # On lit les journaux ; l'année est donnée car les lignes de log SSH ne contiennent pas l'année.
    evenements, lecture = logs.lire_journaux(chemins, config["options"]["annee_journaux"])
    # On garde les compteurs de lecture (lignes lues, reconnues...) pour le résumé.
    etat["lecture_logs"] = lecture
    # Si aucun fichier n'a pu être lu, il n'y a rien à analyser : on lève une erreur de données.
    if not lecture["fichiers_lus"]:
        # raise déclenche l'erreur ; elle sera attrapée par le menu, qui affichera le message sans planter.
        raise ErreurDonnees(f"Aucun fichier de journaux lisible : {', '.join(lecture['fichiers_introuvables'])}")

    # Statistiques : nombre d'échecs/réussites, échecs par IP et par compte, top 3 des IP.
    stats = logs.statistiques(evenements)
    # On mémorise les statistiques dans l'état.
    etat["stats_logs"] = stats
    # On applique les règles de détection R1 et R2 (définies dans la config) : on obtient des alertes.
    alertes = logs.detecter(evenements, config["regles"])
    # On ajoute les alertes à la base ; la fonction renvoie combien sont vraiment nouvelles (sans doublons).
    nouvelles = incidents.ajouter_alertes(etat["base"], alertes)
    # Liste des incidents créés automatiquement (vide par défaut).
    crees = []
    # Si la config le demande, chaque alerte sans incident devient tout de suite un incident.
    if config["options"]["creer_incidents_automatiquement"]:
        crees = incidents.convertir_toutes_les_alertes(etat["base"])  # renvoie les incidents créés
    # On enregistre la base sur le disque pour garder les nouvelles alertes même si on quitte.
    sauvegarder(etat)
    # On résume l'analyse dans le fichier log.
    journal.info("Journaux %s : %d événements, %d alertes (%d nouvelles)", chemins, len(evenements), len(alertes), nouvelles)

    # Path(c).name garde seulement le nom du fichier, sans le dossier, pour un affichage plus court.
    print(f"\nFichiers lus : {', '.join(Path(c).name for c in lecture['fichiers_lus'])}")
    # On signale chaque fichier qui n'a pas été trouvé.
    for c in lecture["fichiers_introuvables"]:
        print(f"  ⚠ fichier introuvable : {c}")
    # Deux f-strings écrites l'une sous l'autre entre parenthèses sont collées en une seule chaîne.
    print(f"  Lignes : {lecture['lignes_total']} lues, {lecture['lignes_reconnues']} reconnues, "
          f"{lecture['lignes_non_reconnues']} non reconnues, {lecture['lignes_vides']} vides")
    # On montre quelques lignes non reconnues pour aider à comprendre ce qui n'a pas été compris.
    for exemple in lecture["exemples_non_reconnues"]:
        print(f"    ? {exemple}")
    print(f"  Événements : {stats['nb_echecs']} échecs, {stats['nb_succes']} réussites")  # bilan global
    # On construit « ip=nombre, ip=nombre » ; si le dictionnaire est vide, « or » affiche "aucun".
    print("  Échecs par IP     : " + (", ".join(f"{ip}={n}" for ip, n in stats["echecs_par_ip"].items()) or "aucun"))
    # Même principe, mais en regroupant les échecs par compte utilisateur.
    print("  Échecs par compte : " + (", ".join(f"{c}={n}" for c, n in stats["echecs_par_compte"].items()) or "aucun"))
    # top3_ip est une liste de couples (ip, nombre) : les 3 IP qui ont le plus d'échecs.
    print("  Top 3 des IP      : " + (", ".join(f"{ip} ({n})" for ip, n in stats["top3_ip"]) or "aucune"))
    # On récupère les paramètres des deux règles pour les rappeler à l'écran.
    r1, r2 = config["regles"]["R1"], config["regles"]["R2"]
    # R1 = trop d'échecs depuis une même IP ; R2 = une connexion réussie juste après plusieurs échecs.
    print(f"\n  Règles : R1 = {r1['nb_echecs']} échecs/IP en {r1['fenetre_minutes']} min | "
          f"R2 = réussite après {r2['nb_echecs']} échecs en {r2['fenetre_minutes']} min")
    # Les alertes déjà connues (même identifiant) ne sont pas ajoutées deux fois : on l'indique.
    print(f"  {len(alertes)} alerte(s) détectée(s), dont {nouvelles} nouvelle(s) "
          f"({len(alertes) - nouvelles} déjà connue(s), ignorée(s))")
    # Une ligne par alerte avec son identifiant, sa gravité, sa date et sa description.
    for a in alertes:
        print(f"   ! {a['id']} [{a['gravite']}] {a['date']} — {a['description']}")
    # Une liste non vide compte comme vrai : on affiche le message seulement si des incidents ont été créés.
    if crees:
        print(f"  {len(crees)} incident(s) créé(s) automatiquement.")


def action_incidents(etat):
    """4. Consulter et mettre à jour les incidents (sous-menu)."""
    # Raccourci vers la base des alertes et incidents.
    base = etat["base"]
    # Boucle infinie : le sous-menu se réaffiche jusqu'à ce que l'utilisateur choisisse 0 (return).
    while True:
        # Affichage du sous-menu.
        print("\n--- Alertes et incidents ---")
        print("1. Lister les alertes")
        print("2. Lister les incidents")
        print("3. Voir le détail d'un incident")
        print("4. Convertir une alerte en incident")
        print("5. Convertir toutes les alertes sans incident")
        print("6. Changer le statut d'un incident")
        print("0. Retour")
        # On lit le choix de l'utilisateur (texte, pas nombre : on compare donc avec "1", "2"...).
        choix = demander("Choix : ")
        # try : si une action échoue (identifiant inconnu, statut invalide...), on affiche l'erreur
        # et on reste dans le sous-menu au lieu de quitter.
        try:
            # Choix 1 : lister toutes les alertes.
            if choix == "1":
                alertes = incidents.lister_alertes(base)  # on récupère la liste des alertes
                if not alertes:  # liste vide : on explique quoi faire
                    print("  Aucune alerte. Lancez d'abord l'analyse des journaux (menu 3).")
                for a in alertes:  # une ligne par alerte
                    # .get('incident') renvoie None au lieu de planter si la clé n'existe pas ;
                    # « or 'aucun' » affiche alors « aucun ».
                    print(f"  {a['id']} {a['regle']} [{a['gravite']}] {a['date']} {a['ip']} "
                          f"→ incident : {a.get('incident') or 'aucun'}")
            # elif = « sinon si » : on teste le choix suivant. Choix 2 : lister les incidents.
            elif choix == "2":
                # On peut filtrer par statut ; Entrée seule donne une chaîne vide.
                filtre = demander("  Statut (OPEN / IN_PROGRESS / RESOLVED, Entrée = tous) : ")
                # « filtre or None » : chaîne vide → None, qui veut dire « pas de filtre, tout afficher ».
                liste = incidents.lister_incidents(base, filtre or None)
                if not liste:  # rien à afficher
                    print("  Aucun incident.")
                for i in liste:  # une ligne par incident, avec ses dates de création et de modification
                    print(f"  {i['id']} [{i['statut']}] {i['gravite']} {i['regle']} {i['ip']} "
                          f"créé {i['date_creation']} modifié {i['date_modification']}")
            # Choix 3 : détail complet d'un incident.
            elif choix == "3":
                # On demande l'identifiant ; si l'incident n'existe pas, la fonction lève une ErreurMetier.
                i = incidents.obtenir_incident(base, demander("  Identifiant (ex : INC-0001) : "))
                # En-tête : identifiant, statut, gravité et règle qui a déclenché l'alerte.
                print(f"  {i['id']} — {i['statut']} — gravité {i['gravite']} — règle {i['regle']}")
                print(f"  IP {i['ip']}, compte(s) {i['compte']}, alerte {i['alerte_id']}")  # origine
                print(f"  {i['description']}")  # description de l'incident
                print(f"  Créé le {i['date_creation']}, modifié le {i['date_modification']}")  # dates
                # L'historique garde la trace de chaque changement (traçabilité).
                for h in i["historique"]:
                    # .get('commentaire', '') renvoie '' si l'entrée n'a pas de commentaire.
                    print(f"    · {h['date']} {h['action']} {h.get('commentaire', '')}".rstrip())
            # Choix 4 : transformer une alerte précise en incident.
            elif choix == "4":
                # On crée l'incident à partir de l'identifiant d'alerte saisi.
                incident = incidents.creer_incident(base, demander("  Identifiant de l'alerte : "))
                sauvegarder(etat)  # on enregistre tout de suite la modification sur le disque
                journal.info("Incident %s créé", incident["id"])  # trace dans le fichier log
                print(f"  Incident {incident['id']} créé (OPEN).")  # confirmation à l'écran
            # Choix 5 : convertir d'un coup toutes les alertes qui n'ont pas encore d'incident.
            elif choix == "5":
                crees = incidents.convertir_toutes_les_alertes(base)  # liste des incidents créés
                sauvegarder(etat)  # on enregistre sur le disque
                # On liste les identifiants créés, ou « - » si aucun.
                print(f"  {len(crees)} incident(s) créé(s) : {', '.join(i['id'] for i in crees) or '-'}")
            # Choix 6 : faire avancer un incident (OPEN → IN_PROGRESS → RESOLVED).
            elif choix == "6":
                ident = demander("  Identifiant de l'incident : ")  # quel incident modifier
                # On vérifie l'identifiant avant de poser les autres questions (inutile de les poser pour rien).
                incidents.obtenir_incident(base, ident)          # erreur claire tout de suite si inconnu
                statut = demander("  Nouveau statut (IN_PROGRESS / RESOLVED) : ")  # nouveau statut voulu
                commentaire = demander("  Commentaire (facultatif) : ")  # note ajoutée à l'historique
                # Le module incidents vérifie que le changement de statut est autorisé, sinon ErreurMetier.
                incident = incidents.changer_statut(base, ident, statut, commentaire)
                sauvegarder(etat)  # on enregistre sur le disque
                journal.info("Incident %s → %s", incident["id"], incident["statut"])  # trace dans le log
                print(f"  {incident['id']} est maintenant {incident['statut']}.")  # confirmation
            # Choix 0 : on quitte le sous-menu et on revient au menu principal.
            elif choix == "0":
                return  # return sort de la fonction, donc aussi de la boucle while
            # else = aucun des choix prévus.
            else:
                print("  Choix invalide.")
        # Les erreurs « métier » (identifiant inconnu, statut interdit...) sont affichées puis on recommence.
        except ErreurMetier as erreur:
            print(f"  ✗ {erreur}")  # « as erreur » donne accès au message de l'erreur


def action_export(etat):
    """5. Exporter les rapports (CSV, JSON, TXT)."""
    # Dossier où écrire les rapports, transformé en Path pour pouvoir utiliser « / » ensuite.
    dossier = Path(etat["config"]["fichiers"]["dossier_sortie"])
    # Liste des fichiers écrits, pour les afficher à la fin.
    fichiers = []
    # Si la supervision n'a pas encore été faite, on la lance automatiquement.
    if etat["supervision"] is None:
        # try : si la supervision échoue (fichier de scénarios absent...), on exporte quand même le reste.
        try:
            action_supervision(etat)
        except ErreurDonnees as erreur:
            print(f"  ⚠ Supervision impossible, pas de CSV : {erreur}")  # on prévient sans arrêter l'export
    # Le CSV de supervision n'est écrit que si on a bien un bilan.
    if etat["supervision"] is not None:
        # append ajoute à la liste le chemin renvoyé par la fonction d'export.
        fichiers.append(rapports.exporter_supervision_csv(etat["supervision"], dossier / "supervision.csv"))
    # Export JSON de toutes les alertes et incidents.
    fichiers.append(rapports.exporter_alertes_incidents_json(etat["base"], dossier / "alertes_incidents.json"))
    # On construit le texte du résumé à partir de tout l'état...
    resume = rapports.construire_resume(etat)
    # ...puis on l'écrit dans un fichier texte.
    fichiers.append(rapports.exporter_resume_txt(resume, dossier / "resume.txt"))
    # [str(f) for f in fichiers] : liste en compréhension, transforme chaque chemin en texte pour le log.
    journal.info("Rapports exportés : %s", [str(f) for f in fichiers])
    print("\nRapports écrits :")  # titre
    for f in fichiers:  # un fichier par ligne
        print(f"  - {f}")


def action_resume(etat):
    """6. Afficher le résumé en console."""
    # print() sans rien affiche une ligne vide, pour séparer du menu.
    print()
    # On affiche le même résumé que celui exporté dans resume.txt.
    print(rapports.construire_resume(etat))


# ---------------------------------------------------------------------------
# Menu et mode automatique
# ---------------------------------------------------------------------------

# Le menu est un dictionnaire : la clé est le numéro tapé, la valeur est un couple (texte affiché, fonction).
# Avantage : on évite une longue suite de if/elif, et ajouter une entrée = ajouter une seule ligne ici.
# On range la fonction elle-même (sans parenthèses), elle sera appelée plus tard.
MENU = {
    "1": ("Charger et valider l'inventaire", action_inventaire),
    "2": ("Exécuter une supervision simulée", action_supervision),
    "3": ("Analyser les journaux SSH", action_logs),
    "4": ("Consulter et mettre à jour les incidents", action_incidents),
    "5": ("Exporter les rapports", action_export),
    "6": ("Afficher le résumé", action_resume),
}


def boucle_menu(etat):
    # Le menu principal tourne en boucle jusqu'au choix 0.
    while True:
        print("\n========== ASSR SENTINEL ==========")  # titre du menu
        # On parcourt MENU ; « _ » veut dire qu'on ignore la fonction ici (on n'affiche que le texte).
        for numero, (libelle, _) in MENU.items():
            print(f"{numero}. {libelle}")  # ex : « 1. Charger et valider l'inventaire »
        print("0. Quitter")  # le 0 n'est pas dans MENU car il ne lance pas d'action
        choix = demander("Choix : ")  # saisie de l'utilisateur
        # 0 : on dit au revoir et on sort de la fonction (donc du programme).
        if choix == "0":
            print("Au revoir.")
            return
        # Numéro qui n'existe pas dans le dictionnaire : on le signale et on réaffiche le menu.
        if choix not in MENU:
            print("Choix invalide : tapez un numéro du menu.")
            continue  # continue repart directement au début de la boucle while
        # try : on protège l'appel de l'action pour que le programme ne s'arrête pas en cas d'erreur.
        try:
            # MENU[choix] donne le couple (texte, fonction) ; [1] prend la fonction, et (etat) l'appelle.
            MENU[choix][1](etat)
        # On attrape nos deux types d'erreurs : données (fichier, JSON) et métier (règle non respectée).
        except (ErreurDonnees, ErreurMetier) as erreur:
            # Une erreur dans une action n'arrête pas le programme : on revient au menu.
            print(f"✗ {erreur}")
            journal.warning("Erreur : %s", erreur)  # on garde aussi la trace de l'erreur dans le log


def mode_auto(etat):
    """Enchaîne tout : inventaire, supervision, journaux, incidents, rapports, résumé."""
    action_inventaire(etat, interactif=False)  # 1. inventaire, sans question de filtre
    action_supervision(etat)  # 2. supervision simulée
    action_logs(etat)  # 3. analyse des journaux SSH (alertes et incidents)
    action_export(etat)  # 5. écriture des rapports CSV, JSON et TXT
    action_resume(etat)  # 6. affichage du résumé à l'écran


# Fonction principale : elle renvoie un code de sortie (0 = succès, autre nombre = problème).
def main(arguments=None):
    # On lit les options de la ligne de commande.
    args = lire_arguments(arguments)
    # Un seul try autour de tout le programme : les erreurs graves sont attrapées ici pour finir proprement.
    try:
        # Chargement de la configuration, des options et des incidents sauvegardés.
        etat = preparer_etat(args)
        # Mise en place du fichier log dans le dossier de sortie.
        configurer_journalisation(etat["config"]["fichiers"]["dossier_sortie"])
        # Avec --auto on enchaîne tout sans menu (pratique pour la démo), sinon on affiche le menu.
        if args.auto:
            mode_auto(etat)
        else:
            boucle_menu(etat)
    # Erreur de données (config absente, JSON invalide...) : on l'affiche et on renvoie le code 1.
    except ErreurDonnees as erreur:
        # file=sys.stderr : le message part sur la sortie d'erreur, séparée de l'affichage normal.
        print(f"ERREUR : {erreur}", file=sys.stderr)
        return 1  # code 1 = erreur de données (voir la docstring en haut du fichier)
    # KeyboardInterrupt = l'utilisateur a appuyé sur Ctrl+C : on quitte sans afficher une longue erreur Python.
    except KeyboardInterrupt:
        print("\nInterruption (Ctrl+C). Les incidents déjà sauvegardés sont conservés.")
        return 130  # 130 est le code habituel sous Linux pour un programme arrêté par Ctrl+C
    # Tout s'est bien passé.
    return 0


# Ce test est vrai seulement quand on lance « python main.py » directement ;
# si un autre fichier (les tests par exemple) fait « import main », le programme ne démarre pas tout seul.
if __name__ == "__main__":
    # sys.exit() termine le programme en transmettant au système le code renvoyé par main() (0, 1 ou 130).
    sys.exit(main())
