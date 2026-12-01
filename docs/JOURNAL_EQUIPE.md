# Journal d'équipe — ASSR Sentinel

> ⚠️ **À compléter par l'équipe.** Ce journal doit refléter ce que VOUS avez réellement fait. Remplacez les *[crochets]*, supprimez ce qui ne s'est pas passé, ajoutez vos vraies difficultés.

## Équipe et répartition

| Membre | Responsabilité principale | Fichiers | Autres contributions |
|---|---|---|---|
| Élève 1 | Inventaire (F1) et supervision (F2) | `src/inventory.py`, `src/supervision.py`, `data/inventaire.*`, `data/scenarios.json` | README, plan de tests, tests `test_inventaire.py` / `test_supervision.py` |
| Élève 2 | Incidents (F4), rapports et sauvegarde (F5), menu (F6) | `main.py`, `src/incidents.py`, `src/rapports.py`, `config.json` | diapos, tests `test_incidents.py` |
| Élève 3 | Journaux SSH et détection R1/R2 (F3) | `src/logs.py`, `data/*.log` | documentation technique, tests `test_logs.py` |
| Tous | — | `src/outils.py` | intégration, relecture croisée, répétition |

## Jalons

| Jalon | Date prévue | Date réelle | Résultat | Commentaire |
|---|---|---|---|---|
| J1–J2 Conception (formats, contrat d'interface) | 25/11 | *[ ]* | *[fait / partiel]* | |
| J3–J5 Premier prototype (inventaire, simulation, lecture logs, menu) | 28/11 | *[ ]* | | |
| J6–J8 Détection et incidents (R1/R2, sauvegarde, exports) | 01/12 | *[ ]* | | |
| J9–J11 Intégration (cas limites, données inédites, tests) | 04/12 | *[ ]* | | |
| J12–J14 Livraison (README, doc, répétition) | 06/12 | *[ ]* | | |
| Soutenance | 07/12 | 07/12 | | |

## Difficultés rencontrées et solutions

| Date | Difficulté | Solution | Qui |
|---|---|---|---|
| *[ ]* | *Ex : les lignes de log sont dans le désordre et réparties sur 2 fichiers* | *Tri de tous les événements par date avant la détection* | *[ ]* |
| *[ ]* | *Ex : relancer l'analyse recréait les mêmes alertes* | *Identifiant d'alerte calculé à partir de la règle, de l'IP et de la date (empreinte SHA-1)* | *[ ]* |
| *[ ]* | *Ex : le format syslog n'a pas d'année* | *Année lue dans config.json (`annee_journaux`)* | *[ ]* |
| *[ ]* | *[à compléter]* | | |

## Réunions

| Date | Présents | Décisions |
|---|---|---|
| *[ ]* | *[ ]* | *[ ]* |

## Contributions (à remplir honnêtement)

| Membre | Ce que j'ai fait moi-même | Ce que j'ai repris / adapté (IA, camarade) | Partie que je sais expliquer |
|---|---|---|---|
| Élève 1 | *[ ]* | *[ ]* | *[ ]* |
| Élève 2 | *[ ]* | *[ ]* | *[ ]* |
| Élève 3 | *[ ]* | *[ ]* | *[ ]* |

## Utilisation des outils d'IA

Voir `docs/ANNEXE_IA.md`.
