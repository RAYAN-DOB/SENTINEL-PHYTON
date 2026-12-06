# Documentation technique — ASSR Sentinel

## 1. Architecture
`main.py` affiche le menu et appelle les modules de `src/`. Chaque module fait une seule chose :

| Module | Rôle |
|---|---|
| `fichiers.py` | lire/écrire du JSON, charger et vérifier la config |
| `inventory.py` | F1 : vérifier chaque machine, garder les bonnes, noter les mauvaises |
| `supervision.py` | F2 : trouver le statut de chaque service dans les scénarios, faire les bilans |
| `logs.py` | F3 : lire les lignes de logs, compter les échecs, règles R1 et R2 |
| `incidents.py` | F4/F5 : alertes, incidents, changements de statut, sauvegarde |
| `rapports.py` | F5 : CSV, JSON et résumé texte |

Les modules de `src/` n'affichent rien : ils renvoient des résultats. Seul `main.py` fait des `print` et des `input`. C'est pour pouvoir les tester facilement.

## 2. Gestion des erreurs
- Fichier introuvable ou JSON cassé → `ErreurFichier` → message clair, et code de sortie 2 au démarrage.
- Action interdite (incident inconnu, mauvaise transition) → `ValueError` → « [REFUSÉ] … », retour au menu.
- Machine ou scénario invalide → ignoré et noté dans les anomalies, le reste continue.

## 3. Données en mémoire
- Machine : `{"id", "nom", "ip", "environnement", "services": [...]}`
- Événement SSH : `{"date", "compte", "ip", "type": "ECHEC" ou "SUCCES"}`
- Alerte : `{"id", "regle", "date", "ip", "gravite", "description", "incident"}`
- Incident : `{"id", "alerte", "ip", "gravite", "description", "statut", "creation", "modification", "historique"}`
- Fichier `data/incidents.json` : `{"alertes": {...}, "incidents": {...}}`

## 4. Lecture des logs
On coupe la ligne en mots avec `split()`. Si le 1er mot est un mois (`Dec`), c'est le format syslog ; sinon on essaie une date ISO. Si le message commence par `Failed` → échec, par `Accepted` → succès. Le compte est le mot après `for` (ou après `user` pour « invalid user »), l'IP est le mot après `from`.
Une ligne illisible n'est pas supprimée en silence : elle est **comptée** (« non reconnues ») et signalée dans les anomalies. Les événements sont **triés par date**, donc l'ordre du fichier n'a pas d'importance.

## 5. Règles de détection (seuils dans config.json)
**R1 — N échecs d'une même IP en M minutes.** Pour chaque échec, on compte les échecs de la même IP entre cette date et cette date + M minutes. Si on atteint N → alerte (gravité MOYENNE). Les échecs déjà couverts par cette alerte ne créent pas de deuxième alerte.

**R2 — succès après au moins N échecs, même compte et même IP, dans les M minutes avant.** Pour chaque connexion réussie, on compte les échecs juste avant. Si on atteint N → alerte CRITIQUE, transformée automatiquement en incident.

## 6. Pas de doublons
- Une ligne de log exactement identique lue deux fois n'est comptée qu'une fois (comptée dans « doublons »).
- L'identifiant d'une alerte est fabriqué avec son contenu : `R1-<ip>-<date>` ou `R2-<ip>-<compte>-<date>`. Relancer l'analyse donne les mêmes identifiants ; une alerte déjà connue n'est pas ajoutée → pas de nouvel incident.

## 7. Incidents
Transitions dans le dictionnaire `TRANSITIONS` : OPEN → IN_PROGRESS → RESOLVED. Tout le reste est refusé. Chaque changement met à jour la date de modification et l'historique. Tout est sauvegardé dans un JSON relu au démarrage. Si ce fichier est cassé, on affiche une erreur et on ne l'écrase pas.
