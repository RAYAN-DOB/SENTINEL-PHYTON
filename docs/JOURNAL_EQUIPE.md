# Journal d'équipe — ASSR Sentinel

> ⚠️ À COMPLÉTER PAR L'ÉQUIPE avec ce qui s'est vraiment passé. Le cahier des charges demande un journal honnête : ne laissez pas ce modèle tel quel.

## Équipe et répartition
| Membre | Rôle principal | Modules | Tests | Partie présentée à l'oral |
|---|---|---|---|---|
| Ayman | Élève 1 — Inventaire & supervision | `inventory.py`, `supervision.py` | tests inventaire, supervision | Diapo 3 |
| Dheeran | Élève 2 — Incidents & rapports | `incidents.py`, `rapports.py` | tests incidents | Diapo 5 |
| Farhan AHMEAD | Élève 3 — Journaux & détection | `logs.py` | tests logs | Diapo 4 |
| Rayan | Élève 4 — Menu, config, tests | `main.py`, `fichiers.py`, `config.json` | lancement des tests, plan de tests | Diapos 1, 2, 6 |

*(Adaptez la répartition à la réalité.)*

## Jalons
| Date | Jalon | Fait | Commentaire |
|---|---|---|---|
| J1–J2 | Conception, formats de données | ☐ | |
| J3–J5 | Prototype : inventaire, simulation, lecture logs, menu | ☐ | |
| J6–J8 | R1/R2, sauvegarde JSON, exports | ☐ | |
| J9–J11 | Intégration, tests, données inédites | ☐ | |
| J12–J14 | README, doc, répétition | ☐ | |

## Difficultés rencontrées (exemples à adapter)
- Fenêtre temporelle de R1 : comment éviter 3 alertes pour la même rafale → on saute la rafale après une alerte.
- Lignes de logs dans le désordre → tri par date avant la détection.
- Doublons d'incidents au 2e lancement → identifiant d'alerte calculé depuis son contenu.
- Format syslog sans année → année dans la configuration.

## Contributions individuelles
*(Chacun écrit 3–4 lignes : ce qu'il a fait, ce qu'il a appris, ce qu'il a vérifié.)*

## Utilisation de l'IA
Voir `ANNEXE_IA.md`.
