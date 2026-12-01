"""
outils.py — Fonctions communes à tous les modules du projet.

On regroupe ici ce dont tout le monde a besoin :
- les deux types d'erreurs du projet (ErreurDonnees et ErreurMetier) ;
- la lecture et l'écriture de fichiers JSON ;
- les dates (format commun à tout le projet) ;
- la vérification d'une adresse IPv4 ;
- le chargement et la vérification de config.json.
"""

# COMMENT LIRE CE FICHIER :
# C'est la « boîte à outils » partagée : les autres modules importent ce qu'il y a ici
# au lieu de réécrire le même code plusieurs fois.
# Ordre du fichier : 1) nos deux erreurs maison, 2) les dates, 3) les adresses IP,
# 4) la lecture/écriture JSON sécurisée, 5) le chargement de config.json.
# La fonction la plus importante est charger_config() tout en bas : elle lit,
# complète et vérifie la configuration avant que le programme ne démarre.

# Module standard qui sait analyser et valider des adresses IP.
import ipaddress
# Module standard pour lire et écrire du JSON.
import json
# Module standard du système d'exploitation, utilisé ici pour os.replace().
import os
# Classe datetime : représente une date + une heure, et sait les convertir en texte.
from datetime import datetime
# Path : manipule les chemins de fichiers proprement, sous Windows comme sous Linux.
from pathlib import Path


# ---------------------------------------------------------------------------
# 1. Les erreurs du projet
# ---------------------------------------------------------------------------

# On crée notre propre type d'erreur en « héritant » d'Exception, la classe de base
# des erreurs Python. Ça permet à main.py de faire « except ErreurDonnees » et de
# distinguer nos erreurs prévues d'un vrai bug.
class ErreurDonnees(Exception):
    """Problème avec un fichier : introuvable, JSON invalide, contenu inattendu.

    main.py l'attrape pour afficher un message clair au lieu de planter.
    """
    # Pas de code dans la classe : la docstring suffit, tout le reste vient d'Exception.


# Deuxième erreur maison, cette fois pour les règles métier (actions interdites).
class ErreurMetier(Exception):
    """Action interdite par les règles du projet.

    Exemples : incident inconnu, passage de RESOLVED à OPEN, alerte déjà
    convertie en incident.
    """
    # Même principe : une classe vide qui sert juste à donner un nom précis à l'erreur.


# ---------------------------------------------------------------------------
# 2. Dates
# ---------------------------------------------------------------------------

# Toutes les dates du projet sont écrites sous ce format : 2026-11-30T10:01:02
# Avantage : trier ces textes par ordre alphabétique = les trier par date.
# %Y = année, %m = mois, %d = jour, %H:%M:%S = heure:minute:seconde.
FORMAT_DATE = "%Y-%m-%dT%H:%M:%S"


# Fonction utilisée partout pour horodater (alertes, incidents, rapports).
def maintenant():
    """Renvoie la date et l'heure actuelles, au format du projet."""
    # datetime.now() donne l'heure du PC, strftime() la transforme en texte au bon format.
    return datetime.now().strftime(FORMAT_DATE)


# Même chose mais pour une date qu'on a déjà (pas forcément l'heure actuelle).
def date_en_texte(date):
    """Transforme un objet datetime en texte au format du projet."""
    # strftime = « string format time » : objet date -> texte.
    return date.strftime(FORMAT_DATE)


# Fonction inverse : on part d'un texte et on obtient un objet date qu'on peut comparer.
def lire_date(texte):
    """Transforme un texte de date ISO en objet datetime.

    Accepte « 2026-11-30T10:01:02 », « 2026-11-30 10:01:02 »,
    et un fuseau à la fin (« Z » ou « +01:00 »), qui est ignoré :
    toutes les dates sont considérées comme de l'heure locale.
    Lève ValueError si le texte n'est pas une date valide.
    """
    # str() au cas où on reçoit autre chose qu'un texte, strip() enlève les espaces autour,
    # et fromisoformat() comprend le format ISO standard (avec T ou espace au milieu).
    date = datetime.fromisoformat(str(texte).strip())
    # On supprime le fuseau horaire et les microsecondes pour pouvoir comparer
    # toutes les dates entre elles (Python refuse de comparer une date avec et sans fuseau).
    return date.replace(tzinfo=None, microsecond=0)


# ---------------------------------------------------------------------------
# 3. Adresses IP
# ---------------------------------------------------------------------------

# Vérifie une IP sans faire planter le programme si elle est fausse.
def ip_valide(texte):
    """Renvoie True si le texte est une adresse IPv4 valide (ex : 192.168.1.10)."""
    # On « essaie » : si la conversion échoue, on tombe dans le except.
    try:
        # IPv4Address() vérifie 4 nombres entre 0 et 255 séparés par des points ;
        # si l'adresse est mauvaise (ex : 300.1.1.1), il lève une ValueError.
        ipaddress.IPv4Address(str(texte).strip())
        return True  # Aucune erreur : l'adresse est valide.
    except ValueError:  # L'adresse a été refusée par IPv4Address.
        return False  # On répond simplement « non valide » au lieu de planter.


# ---------------------------------------------------------------------------
# 4. Fichiers JSON
# ---------------------------------------------------------------------------

# Lecture d'un fichier JSON avec des messages d'erreur clairs pour l'utilisateur.
def lire_json(chemin):
    """Lit un fichier JSON et renvoie son contenu.

    Lève ErreurDonnees avec un message compréhensible si le fichier
    n'existe pas ou si son contenu n'est pas du JSON valide.
    """
    chemin = Path(chemin)  # On convertit en objet Path pour utiliser ses méthodes pratiques.
    if not chemin.is_file():  # Le fichier n'existe pas (ou c'est un dossier).
        raise ErreurDonnees(f"Fichier introuvable : {chemin}")  # On arrête avec notre erreur maison.
    try:
        # « utf-8-sig » lit l'UTF-8 normal mais ignore aussi le BOM, ce caractère invisible
        # que Bloc-notes ou Excel ajoutent parfois au début du fichier.
        # Le « with » referme le fichier automatiquement, même en cas d'erreur.
        with open(chemin, encoding="utf-8-sig") as fichier:
            return json.load(fichier)  # Transforme le texte JSON en dict / list Python.
    except json.JSONDecodeError as erreur:  # Le fichier existe mais le JSON est mal écrit.
        # On relance notre propre erreur avec la ligne et la colonne du problème,
        # pour que l'utilisateur sache où corriger son fichier.
        raise ErreurDonnees(
            f"JSON invalide dans {chemin} (ligne {erreur.lineno}, "  # lineno = numéro de ligne
            f"colonne {erreur.colno}) : {erreur.msg}"  # colno = colonne, msg = explication
        ) from erreur  # « from » garde l'erreur d'origine attachée, utile pour déboguer.
    except UnicodeDecodeError as erreur:  # Le fichier n'est pas du texte UTF-8 (ex : binaire).
        # Même idée : on remplace l'erreur technique par un message compréhensible.
        raise ErreurDonnees(f"Le fichier {chemin} n'est pas un texte UTF-8 lisible.") from erreur


# Écriture « atomique » : le fichier est soit l'ancien, soit le nouveau, jamais à moitié écrit.
def ecrire_json(chemin, donnees):
    """Écrit des données dans un fichier JSON, sans risque de le corrompre.

    On écrit d'abord dans un fichier temporaire, puis on le renomme.
    Si le programme s'arrête pendant l'écriture, l'ancien fichier
    reste intact : les données existantes ne sont jamais perdues.
    """
    chemin = Path(chemin)  # Conversion en objet Path.
    # On crée le dossier de destination s'il n'existe pas (parents=True : toute l'arborescence,
    # exist_ok=True : pas d'erreur s'il existe déjà).
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_name(chemin.name + ".tmp")  # Ex : incidents.json -> incidents.json.tmp
    # On écrit dans le .tmp, en UTF-8 pour garder les accents.
    with open(temporaire, "w", encoding="utf-8") as fichier:
        # ensure_ascii=False : écrit « é » tel quel au lieu de « \u00e9 » ;
        # indent=2 : JSON indenté, lisible par un humain.
        json.dump(donnees, fichier, ensure_ascii=False, indent=2)
    # os.replace remplace l'ancien fichier par le .tmp en une seule opération :
    # si le programme plante avant, l'ancien fichier est toujours intact.
    os.replace(temporaire, chemin)


# ---------------------------------------------------------------------------
# 5. Configuration (config.json)
# ---------------------------------------------------------------------------

# Les seuls niveaux de gravité autorisés (un tuple : liste qu'on ne peut pas modifier).
GRAVITES = ("BASSE", "MOYENNE", "HAUTE", "CRITIQUE")

# Valeurs utilisées quand une clé manque dans config.json
# Grâce à ça, l'utilisateur n'a besoin d'écrire dans config.json que ce qu'il veut changer.
CONFIG_PAR_DEFAUT = {
    # Section des chemins de fichiers (entrées et sorties du programme).
    "fichiers": {
        "inventaire": "data/inventaire.json",  # Liste des machines et services à surveiller.
        "scenarios": "data/scenarios.json",  # Résultats simulés des tests de supervision.
        "journaux": ["data/auth.log"],  # Journaux d'authentification à analyser (une liste).
        "incidents": "out/incidents.json",  # Base où on enregistre alertes et incidents.
        "dossier_sortie": "out",  # Dossier où on écrit les rapports.
    },
    # Section des règles de détection d'attaques.
    "regles": {
        # R1 : 5 échecs de connexion en 10 minutes depuis la même IP -> alerte MOYENNE.
        "R1": {"actif": True, "nb_echecs": 5, "fenetre_minutes": 10, "gravite": "MOYENNE"},
        # R2 : connexion RÉUSSIE après 3 échecs (même compte, même IP) en 10 minutes -> HAUTE,
        # car ça ressemble à un mot de passe trouvé par force brute.
        "R2": {"actif": True, "nb_echecs": 3, "fenetre_minutes": 10, "gravite": "HAUTE"},
    },
    # Section des options diverses.
    "options": {
        "annee_journaux": None,  # None = « pas précisé », on prendra l'année en cours.
        "creer_incidents_automatiquement": False,  # Par défaut, l'analyste crée les incidents lui-même.
    },
}


# Transforme un chemin écrit dans config.json en vrai chemin utilisable.
def resoudre_chemin(chemin, dossier_config):
    """Trouve le vrai chemin d'un fichier écrit dans la configuration.

    Règle : un chemin relatif est cherché d'abord à côté de config.json,
    puis depuis le dossier où on lance le programme.
    S'il n'existe nulle part (fichier de sortie pas encore créé),
    on le place à côté de config.json.
    """
    chemin = Path(chemin)  # Conversion en objet Path.
    if chemin.is_absolute():  # Chemin complet (ex : C:\...) : rien à chercher.
        return chemin  # On le renvoie tel quel.
    a_cote_config = Path(dossier_config) / chemin  # L'opérateur « / » colle deux morceaux de chemin.
    if a_cote_config.exists():  # 1er essai : le fichier est à côté de config.json.
        return a_cote_config
    if chemin.exists():  # 2e essai : depuis le dossier où on a lancé le programme.
        return chemin
    return a_cote_config  # Introuvable (fichier de sortie à créer) : on le mettra à côté de config.json.


# Le « _ » au début du nom signale une fonction interne, utilisée seulement dans ce fichier.
def _verifier_entier_positif(valeur, nom):
    """Vérifie qu'une valeur est un entier >= 1 (True/False refusés)."""
    # On teste bool en premier car en Python True est aussi un int (True vaut 1) :
    # sans ce test, « nb_echecs": true » serait accepté par erreur.
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 1:
        # !r affiche la valeur « brute » (avec guillemets si c'est un texte) pour bien voir l'erreur.
        raise ErreurDonnees(f"Configuration : « {nom} » doit être un entier supérieur ou égal à 1 (reçu : {valeur!r}).")


# Même vérification, mais on accepte aussi les nombres à virgule (ex : 2.5 minutes).
def _verifier_nombre_positif(valeur, nom):
    """Vérifie qu'une valeur est un nombre > 0."""
    # isinstance(valeur, (int, float)) : vrai si c'est un entier OU un décimal.
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or valeur <= 0:
        # Message clair qui indique la clé fautive et la valeur reçue.
        raise ErreurDonnees(f"Configuration : « {nom} » doit être un nombre supérieur à 0 (reçu : {valeur!r}).")


# Fonction principale du fichier : appelée au démarrage par main.py.
def charger_config(chemin):
    """Charge config.json, complète les valeurs manquantes et vérifie tout.

    Renvoie un dictionnaire prêt à l'emploi, avec des chemins de fichiers
    déjà résolus. Lève ErreurDonnees si une valeur est incorrecte.
    """
    chemin = Path(chemin)  # Conversion en objet Path.
    donnees = lire_json(chemin)  # Lecture du fichier (erreur claire s'il manque ou est invalide).
    if not isinstance(donnees, dict):  # Le JSON doit être un objet { }, pas une liste ou un nombre.
        # Les doubles accolades {{...}} dans une f-string affichent de vraies accolades.
        raise ErreurDonnees(f"{chemin} doit contenir un objet JSON {{...}}.")

    # On part des valeurs par défaut, puis on remplace par celles du fichier.
    config = {}  # Dictionnaire final qu'on va remplir section par section.
    for section, valeurs_defaut in CONFIG_PAR_DEFAUT.items():  # Parcourt fichiers, regles, options.
        valeurs_fichier = donnees.get(section, {})  # .get() renvoie {} si la section est absente.
        if not isinstance(valeurs_fichier, dict):  # La section doit être un objet { }.
            raise ErreurDonnees(f"Configuration : la section « {section} » doit être un objet {{...}}.")
        # {**a, **b} fusionne deux dictionnaires : on copie les valeurs par défaut,
        # puis celles du fichier écrasent celles qui ont la même clé.
        config[section] = {**valeurs_defaut, **valeurs_fichier}

    # Règles de détection : on complète chaque règle puis on vérifie ses valeurs.
    for nom_regle in ("R1", "R2"):  # On traite les deux règles de la même façon.
        # Fusion au niveau de la règle elle-même : si config.json ne donne que « gravite »,
        # on garde quand même nb_echecs, fenetre_minutes et actif par défaut.
        regle = {**CONFIG_PAR_DEFAUT["regles"][nom_regle], **config["regles"].get(nom_regle, {})}
        # Le nombre d'échecs doit être un entier >= 1 ; le nom complet sert au message d'erreur.
        _verifier_entier_positif(regle["nb_echecs"], f"regles.{nom_regle}.nb_echecs")
        # La fenêtre de temps doit être un nombre > 0.
        _verifier_nombre_positif(regle["fenetre_minutes"], f"regles.{nom_regle}.fenetre_minutes")
        regle["gravite"] = str(regle["gravite"]).upper()  # Majuscules : « haute » devient « HAUTE ».
        if regle["gravite"] not in GRAVITES:  # La gravité doit faire partie de la liste autorisée.
            # ', '.join(GRAVITES) affiche les choix possibles séparés par des virgules.
            raise ErreurDonnees(f"Configuration : gravité de {nom_regle} inconnue ({regle['gravite']}). Choix : {', '.join(GRAVITES)}.")
        regle["actif"] = bool(regle["actif"])  # Force un vrai booléen True/False.
        config["regles"][nom_regle] = regle  # On range la règle complète et vérifiée.

    # Année des journaux au format « Nov 30 10:01:02 » (ce format n'a pas d'année).
    annee = config["options"]["annee_journaux"]  # Valeur lue (ou None par défaut).
    if annee is None:  # Pas d'année donnée dans config.json...
        config["options"]["annee_journaux"] = datetime.now().year  # ... on prend l'année en cours.
    else:  # Une année a été donnée : on vérifie que c'est bien un entier positif.
        _verifier_entier_positif(annee, "options.annee_journaux")

    # Chemins : « journaux » peut être un seul texte ou une liste.
    fichiers = config["fichiers"]  # Raccourci pour écrire moins.
    if isinstance(fichiers["journaux"], str):  # Un seul chemin écrit comme texte...
        fichiers["journaux"] = [fichiers["journaux"]]  # ... on le met dans une liste d'un élément.
    if not isinstance(fichiers["journaux"], list):  # Ni texte ni liste : valeur incorrecte.
        raise ErreurDonnees("Configuration : « fichiers.journaux » doit être un chemin ou une liste de chemins.")

    dossier = chemin.parent  # Dossier qui contient config.json (point de départ des chemins relatifs).
    for cle in ("inventaire", "scenarios", "incidents", "dossier_sortie"):  # Chaque chemin simple...
        fichiers[cle] = str(resoudre_chemin(fichiers[cle], dossier))  # ... est remplacé par le vrai chemin.
    # Liste en compréhension : on applique resoudre_chemin à chaque journal de la liste.
    fichiers["journaux"] = [str(resoudre_chemin(j, dossier)) for j in fichiers["journaux"]]

    config["chemin_config"] = str(chemin)  # On mémorise d'où vient la config (utile pour l'affichage).
    return config  # Config complète, vérifiée et prête à l'emploi.
