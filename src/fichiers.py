"""Lecture et écriture des fichiers JSON (utilisé par tous les modules)."""
import json
import os


class ErreurFichier(Exception):
    """Fichier introuvable ou JSON invalide."""


def lire_json(chemin):
    """Lit un fichier JSON. Lève ErreurFichier avec un message clair si problème."""
    if not os.path.isfile(chemin):
        raise ErreurFichier("Fichier introuvable : " + chemin)
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise ErreurFichier(f"JSON invalide dans {chemin} (ligne {e.lineno})")


def ecrire_json(donnees, chemin):
    """Écrit des données dans un fichier JSON (crée le dossier si besoin)."""
    dossier = os.path.dirname(chemin)
    if dossier:
        os.makedirs(dossier, exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=2)


def charger_config(chemin):
    """Charge config.json et vérifie que les seuils sont des entiers positifs."""
    config = lire_json(chemin)
    for cle in ("inventaire", "scenarios", "logs", "incidents", "sortie", "annee_logs", "regles"):
        if cle not in config:
            raise ErreurFichier("config : clé manquante : " + cle)
    for regle in ("R1", "R2"):
        for cle in ("seuil", "minutes"):
            valeur = config["regles"].get(regle, {}).get(cle)
            if not isinstance(valeur, int) or valeur <= 0:
                raise ErreurFichier(f"config : regles.{regle}.{cle} doit être un entier > 0")
    return config
