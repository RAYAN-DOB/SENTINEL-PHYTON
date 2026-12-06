# Journal d'équipe — ASSR Sentinel

## Équipe et répartition
| Membre | Rôle principal | Modules | Tests | Partie présentée à l'oral |
|---|---|---|---|---|
| Ayman | Élève 1 — Inventaire & supervision | `inventory.py`, `supervision.py` | tests inventaire, supervision | Diapo 3 |
| Dheeran | Élève 2 — Incidents & rapports | `incidents.py`, `rapports.py` | tests incidents | Diapo 5 |
| Farhan AHMEAD | Élève 3 — Journaux & détection | `logs.py` | tests logs | Diapo 4 |
| Rayan DOB | Élève 4 — Menu, config, tests, chef de projet | `main.py`, `fichiers.py`, `config.json` | lancement des tests, plan de tests | Diapos 1, 2, 6 |

## Jalons
| Date | Jalon | Fait | Commentaire |
|---|---|---|---|
| 23/11 | Cahier des charges et données du prof (`auth.log`, `machines.csv`, `config.json`) | ☑ | Groupe de 4 formé sur Discord |
| 30/11 | Première version complète du groupe | ☑ | Partagée sur Discord, jugée trop longue à expliquer à l'oral |
| 01/12 | Dépôt GitHub créé (RAYAN-DOB/SENTINEL-PHYTON), collaborateurs invités | ☑ | Code commenté ligne par ligne + essai d'interface graphique |
| 06/12 | Version simplifiée (branche `version-simple`) | ☑ | Poussée par Farhan, c'est la version retenue |
| 06/12 | Recette avec les logs du prof, correction, 16 tests OK | ☑ | Voir « Difficultés » |
| 06/12 | Commentaires dans chaque fichier, README, documentation | ☑ | Branche `main` |
| 07/12 | Soutenance | | |

## Difficultés rencontrées
- **Version trop complexe** : la première version (plusieurs centaines de lignes de plus) était difficile à expliquer par chacun. On a choisi une version plus simple, un fichier = un rôle.
- **Logs fournis sur Learn** : leur format (`2026-11-23 09:01:12 sshd: ...`) a un espace entre la date et l'heure. L'heure était perdue (tout à 00:00), ce qui donnait une fausse alerte R1. Corrigé dans `lire_date` (logs.py) et protégé par le test `test_format_du_prof_garde_l_heure`.
- **Fenêtre temporelle de R1** : éviter plusieurs alertes pour la même rafale → on saute la rafale après une alerte.
- **Lignes de logs dans le désordre** → tri par date avant la détection.
- **Doublons d'incidents au 2e lancement** → identifiant d'alerte calculé depuis son contenu (2e lancement : « 0 nouvelle »).
- **Format syslog sans année** → année dans `config.json`.

## Contributions individuelles
- **Ayman** : inventaire (vérification des IP, des ports, des doublons et des champs manquants) et supervision simulée UP/DOWN/ERROR avec le taux de disponibilité.
- **Dheeran** : alertes et incidents (OPEN → IN_PROGRESS → RESOLVED, sauvegarde JSON) et export des 3 rapports CSV/JSON/TXT.
- **Farhan** : lecture des journaux SSH (formats ISO et syslog) et règles R1/R2 ; a poussé la version simplifiée retenue par le groupe.
- **Rayan** : chef de projet (dépôt GitHub, accès des membres, organisation sur Discord), menu `main.py`, lecture de la configuration et des fichiers (`fichiers.py`), lancement des tests et plan de tests ; a testé avec les logs du prof et fait corriger le format de date.

## Utilisation de l'IA
Voir `ANNEXE_IA.md`.
