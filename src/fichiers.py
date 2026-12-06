"""Lecture et écriture des fichiers JSON (utilisé par tous les modules)."""
# FONCTIONNALITÉ : tous les fichiers du projet (config, inventaire, scénarios, incidents)
# sont en JSON. Ce module les lit et les écrit à UN SEUL endroit, et transforme
# toute erreur de fichier en message clair au lieu d'un plantage.

import json  # module Python pour lire et écrire du JSON
import os    # module Python pour savoir si un fichier existe et créer des dossiers


class ErreurFichier(Exception):
    """Fichier introuvable ou JSON invalide."""
    # Notre propre type d'erreur : main.py l'attrape et affiche [ERREUR] sans planter.


def lire_json(chemin):
    """Lit un fichier JSON. Lève ErreurFichier avec un message clair si problème."""
    # Si le fichier n'existe pas...
    if not os.path.isfile(chemin):
        # ... on lève notre erreur avec un message compréhensible
        raise ErreurFichier("Fichier introuvable : " + chemin)
    # try = on essaie ; si une erreur arrive, on passe dans le "except"
    try:
        # on ouvre le fichier en lecture, en UTF-8 (pour les accents) ; "with" le referme tout seul
        with open(chemin, encoding="utf-8") as f:
            # json.load transforme le texte JSON en listes / dictionnaires Python
            return json.load(f)
    # si le JSON est mal écrit (virgule en trop, accolade manquante...)
    except json.JSONDecodeError as e:
        # on le dit clairement, avec le numéro de la ligne fautive
        raise ErreurFichier(f"JSON invalide dans {chemin} (ligne {e.lineno})")


def ecrire_json(donnees, chemin):
    """Écrit des données dans un fichier JSON (crée le dossier si besoin)."""
    # on récupère le dossier du fichier (ex : "out" pour "out/resume.json")
    dossier = os.path.dirname(chemin)
    # s'il y a un dossier dans le chemin...
    if dossier:
        # ... on le crée s'il n'existe pas (exist_ok=True : pas d'erreur s'il existe déjà)
        os.makedirs(dossier, exist_ok=True)
    # on ouvre le fichier en écriture ("w"), en UTF-8
    with open(chemin, "w", encoding="utf-8") as f:
        # on écrit les données : ensure_ascii=False garde les accents, indent=2 rend le fichier lisible
        json.dump(donnees, f, ensure_ascii=False, indent=2)


def charger_config(chemin):
    """Charge config.json et vérifie que les seuils sont des entiers positifs."""
    # FONCTIONNALITÉ : les seuils se changent dans config.json, sans toucher au code.
    # on lit le fichier de configuration
    config = lire_json(chemin)
    # on vérifie que chaque réglage obligatoire est présent
    for cle in ("inventaire", "scenarios", "logs", "incidents", "sortie", "annee_logs", "regles"):
        # s'il en manque un...
        if cle not in config:
            # ... message clair plutôt qu'un plantage plus tard
            raise ErreurFichier("config : clé manquante : " + cle)
    # pour chacune des deux règles de détection...
    for regle in ("R1", "R2"):
        # ... on regarde le seuil (nombre d'échecs) et la durée (minutes)
        for cle in ("seuil", "minutes"):
            # on lit la valeur ; .get(...) renvoie None au lieu de planter si elle manque
            valeur = config["regles"].get(regle, {}).get(cle)
            # la valeur doit être un nombre entier plus grand que 0
            if not isinstance(valeur, int) or valeur <= 0:
                # sinon : erreur claire (ex : seuil = -1 ou "abc")
                raise ErreurFichier(f"config : regles.{regle}.{cle} doit être un entier > 0")
    # tout est bon : on renvoie la configuration
    return config
