# Plan de tests — ASSR Sentinel

**Version testée** : Python 3.11+ — **Date d'exécution** : 30/11/2026 — **Testeur** : *[à compléter]*

Légende du type : **A** = test automatisé (`tests/`), **M** = test manuel (commande ou menu).
Lancer tous les tests automatisés : `python -m unittest discover -s tests -v` → **34 tests, tous OK** (voir `out/exemples/resultats_tests.txt`).

| N° | Fonction | Cas testé | Données / action | Résultat attendu | Résultat obtenu | Type | Test auto correspondant |
|---|---|---|---|---|---|---|---|
| 1 | F1 | IP invalide | machine avec `192.168.10.300` | machine rejetée, anomalie « adresse IPv4 invalide » | ✅ conforme | A + M | `test_ip_invalide_rejetee` |
| 2 | F1 | Port hors limites | service sur le port 70000 | machine rejetée, anomalie « port invalide » | ✅ conforme | A + M | `test_port_70000_rejete` |
| 3 | F1 | Identifiant dupliqué | 2 machines `SRV-WEB-01` | 1re gardée, 2e rejetée, les machines suivantes traitées | ✅ conforme | A + M | `test_identifiant_duplique_rejete_sans_arreter_le_reste` |
| 4 | F1 | Champ manquant | machine sans `ip` | rejetée, anomalie « champ manquant : ip » | ✅ conforme | A + M | `test_champ_manquant_signale` |
| 5 | F1/F2 | Inventaire vide | `config_inventaire_vide.json --auto` | message « Inventaire vide », bilan 0 %, pas de plantage | ✅ conforme | A + M | `test_inventaire_vide`, `test_inventaire_vide_sans_division_par_zero` |
| 6 | F2 | Service sans résultat | SRV-TEST-02 port 8080 absent du scénario | statut ERROR « aucun résultat », autres services traités | ✅ conforme | A + M | `test_service_sans_resultat_passe_en_error` |
| 7 | F2 | Plusieurs résultats pour un service | port 80 : DOWN à 09:00 puis UP à 09:05 | le plus récent (UP) est retenu | ✅ conforme | A + M | `test_le_resultat_le_plus_recent_gagne` |
| 8 | F3 | Lignes malformées et fichier vide | `auth.log` (heure 25:99, IP 999.x, texte libre) + `journal_vide.log` | lignes comptées « non reconnues », aucun arrêt | ✅ conforme (7 non reconnues sur 28) | A + M | `test_lignes_malformees_refusees`, `test_fichier_vide_et_lignes_non_reconnues_comptees` |
| 9 | F3 | Ordre chronologique non garanti | ligne 08:11:30 placée après 08:12:05, échecs répartis sur 2 fichiers | détection fondée sur les dates | ✅ conforme | A + M | `test_r1_fonde_sur_les_dates_et_pas_sur_l_ordre_du_fichier` |
| 10 | F3 | R1 dans la fenêtre | 203.0.113.10 : 5 échecs entre 08:10:00 et 08:12:50 (N=5, M=10) | 1 alerte R1 | ✅ conforme | A + M | `test_r1_declenchee_dans_la_fenetre` |
| 11 | F3 | R1 hors fenêtre | 192.0.2.50 : 5 échecs espacés de 7 min | aucune alerte R1 | ✅ conforme | A + M | `test_r1_pas_declenchee_hors_fenetre` |
| 12 | F3 | R2 + contre-exemple | admin@198.51.100.7 : 4 échecs puis réussite ; alice@10.0.0.25 : 2 échecs puis réussite | 1 alerte R2 (admin), aucune pour alice | ✅ conforme | A + M | `test_r2_declenchee`, `test_r2_contre_exemple_*` |
| 13 | F3 | Seuil changé dans le JSON | `config_seuils_bas.json` (R1 : 3 en 15 min, R2 : 2 en 5 min) | plus d'alertes (6), sans modifier le code | ✅ conforme | A + M | `test_seuil_lu_dans_la_config_et_valeur_invalide_refusee` |
| 14 | F4 | Transitions de statut | OPEN→RESOLVED, IN_PROGRESS→OPEN, RESOLVED→IN_PROGRESS, INC-0099 | toutes refusées avec message clair ; OPEN→IN_PROGRESS→RESOLVED accepté | ✅ conforme | A + M | `test_transitions_interdites`, `test_cycle_complet_*`, `test_identifiants_inconnus_*` |
| 15 | F5 | Persistance et doublons | `--auto` deux fois, puis redémarrage et menu 4 → 2 | 2e lancement : « 0 nouvelle, 2 déjà connues » ; incidents et historique retrouvés | ✅ conforme | A + M | `test_persistance_entre_deux_executions`, `test_pas_de_doublon` |
| 16 | F6 | Fichier introuvable / JSON invalide | `--inventaire nexistepas.json --auto` ; `config_json_casse.json` | message clair, code de sortie 1 | ✅ conforme | A + M | `test_fichier_introuvable_et_json_invalide` |
| 17 | F5 | Exports | menu 5 | `supervision.csv`, `alertes_incidents.json`, `resume.txt` créés | ✅ conforme | A + M | `test_exports_csv_et_json` |

## Tests à rejouer le jour de la soutenance (données du prof)

| Action | Commande |
|---|---|
| Nouvel inventaire / logs / scénario | `python main.py --inventaire <fichier> --journaux <log1> <log2> --scenarios <fichier> --sortie out/prof --incidents out/prof/incidents.json` |
| Nouvelle configuration | `python main.py --config <config_du_prof.json>` |
| Redémarrage | relancer la même commande, menu 4 → 2 |
| Tests automatisés | `python -m unittest discover -s tests -v` |

*Conseil : utiliser `--sortie out/prof --incidents out/prof/incidents.json` pour ne pas mélanger les incidents de démo avec ceux des données du prof.*
