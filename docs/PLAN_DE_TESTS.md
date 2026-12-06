# Plan de tests

Tests automatiques : `python -m unittest -v` → **16 tests, tous OK** (relancés le 06/12/2026 avec Python 3.13).

| N° | Cas | Attendu | Résultat | Test automatique |
|---|---|---|---|---|
| 1 | IP 300.1.1.1 | refusée | OK | `test_ip` |
| 2 | Port 70000 | refusé | OK | `test_port` |
| 3 | Id en double, nom manquant | machine rejetée, anomalie | OK | `test_doublon_et_champ_manquant` |
| 4 | Inventaire vide | bilan à 0, pas de division par zéro | OK | `test_bilan_vide_sans_division_par_zero` |
| 5 | Service : résultat le plus récent / aucun résultat | DOWN / ERROR | OK | `test_statut_le_plus_recent_ou_error` |
| 6 | Logs ISO et syslog | les deux lus | OK | `test_deux_formats` |
| 6 bis | Logs fournis sur Learn (« 2026-11-23 09:01:12 sshd: ») | l'heure est gardée | OK | `test_format_du_prof_garde_l_heure` |
| 7 | Ligne cassée, fichier vide | comptée, pas de plantage | OK | `test_ligne_cassee_et_fichier_vide` |
| 8 | R1 : 5 échecs en 4 min, dans le désordre | 1 alerte | OK | `test_r1_dans_la_fenetre_meme_dans_le_desordre` |
| 9 | R1 : 5 échecs espacés de 6 min | aucune alerte | OK | `test_r1_hors_fenetre_pas_d_alerte` |
| 10 | R2 : 3 échecs puis succès | 1 alerte | OK | `test_r2_alerte` |
| 11 | R2 : 2 échecs puis succès | aucune alerte | OK | `test_r2_contre_exemple` |
| 12 | OPEN → RESOLVED directement | refusé | OK | `test_transitions` |
| 13 | Incident INC-999 | refusé | OK | `test_incident_inconnu` |
| 14 | Même alerte ajoutée deux fois | pas de doublon | OK | `test_pas_de_doublon` |
| 15 | Sauvegarde puis relecture | incident retrouvé | OK | `test_sauvegarde_et_relecture` |
| 16 | Config introuvable ou JSON cassé | message + code 2 | OK | manuel |
| 17 | `python main.py tout` deux fois | 2e fois : « 0 nouvelle(s) » | OK | manuel |
| 18 | Choix « 9 » dans le menu | « Choix invalide » | OK | manuel |
| 19 | `--config config_test.json tout` | autres seuils appliqués | OK | manuel |

Tests manuels refaits le 06/12/2026 : config introuvable → « [ERREUR] Fichier introuvable » et code de sortie 2 ; `tout` deux fois → « 3 alerte(s) dont 0 nouvelle(s) » ; choix 9 → « Choix invalide » ; `config_test.json` → 7 alertes au lieu de 3.
