# ASSR Sentinel — Documentation technique

*Projet de synthèse LP ASSR — équipe de 3 — soutenance du 7 décembre 2026*

## 1. Architecture

Un module par responsabilité. `main.py` enchaîne les appels et affiche ; la logique est dans `src/`.

| Module | Rôle | Fonctions principales |
|---|---|---|
| `outils.py` | commun | `ErreurDonnees`, `ErreurMetier`, `lire_json`, `ecrire_json`, `ip_valide`, `charger_config` |
| `inventory.py` | F1 inventaire | `charger_inventaire`, `valider_machine`, `valider_inventaire`, `filtrer_par_environnement` |
| `supervision.py` | F2 supervision simulée | `charger_scenarios`, `superviser`, `pourcentage` |
| `logs.py` | F3 journaux SSH | `lire_journaux`, `statistiques`, `detecter_r1`, `detecter_r2` |
| `incidents.py` | F4 incidents + sauvegarde | `charger_base`, `sauvegarder_base`, `ajouter_alertes`, `creer_incident`, `changer_statut` |
| `rapports.py` | F5 rapports | `exporter_supervision_csv`, `exporter_alertes_incidents_json`, `construire_resume` |
| `main.py` | F6 interface | menu, sous-menu incidents, `--auto`, arguments, codes de sortie |

Flux : `config.json` → inventaire → supervision → journaux → alertes → incidents (⇄ `out/incidents.json`) → rapports.

**Erreurs.** `ErreurDonnees` (fichier introuvable, JSON invalide, configuration incorrecte) : message clair et **code de sortie 1** au démarrage ou en `--auto`, retour au menu sinon. `ErreurMetier` (incident inconnu, transition interdite) : message, rien n'est modifié. Une donnée invalide **dans** un fichier (une machine, un résultat, une ligne de log) est ignorée, comptée comme anomalie, et le traitement continue.

## 2. Formats des données

Détail complet dans le README (§5).
- **Inventaire** (JSON ou CSV) : `id`, `nom`, `ip`, `environnement` (production/test), `services` = liste de `{nom, port, delai}`.
- **Scénarios** : `{date, machine, port, statut (UP/DOWN/ERROR), message}`.
- **Journaux** : date au format syslog (`Nov 30 08:10:00`) ou ISO (`2026-11-30T08:10:00+01:00`), suivie d'une ligne OpenSSH `Failed …` ou `Accepted …`.
- **Alerte** : `id, regle, date, ip, compte, gravite, description, incident`.
- **Incident** : `id, alerte_id, regle, ip, compte, gravite, description, statut, date_creation, date_modification, historique`.
- Les dates internes sont au format `2026-11-30T08:10:00`, que l'on peut trier comme du texte.

## 3. Validation (F1, F2)

- Machine rejetée si : champ manquant, IPv4 invalide (module `ipaddress`), environnement inconnu, port hors 1–65535, délai ≤ 0.
- Identifiant dupliqué : la première machine est gardée, les suivantes sont rejetées.
- Supervision : pour chaque service, on garde le résultat **le plus récent**. Un service sans résultat passe en **ERROR**. Un résultat pour une machine ou un port inconnu est signalé comme anomalie.
- Inventaire vide : bilan à zéro, sans division par zéro (fonction `pourcentage`).

## 4. Journaux et règles de détection (F3)

**Lecture.** Une ligne dont la date est impossible (`25:99:00`), l'IP invalide (`999.1.1.1`) ou le texte tronqué est **comptée comme non reconnue**, jamais supprimée en silence. Ensuite, **tous les événements sont triés par date** : la détection ne dépend ni de l'ordre des lignes ni de l'ordre des fichiers.

**R1 — N échecs d'une même IP en M minutes** (fenêtre glissante). Pour chaque IP, on garde la liste de ses échecs récents et on retire ceux qui ont plus de M minutes d'écart avec le dernier. Dès que la liste atteint N échecs → alerte, puis la liste est vidée : une rafale donne une seule alerte. Un écart d'exactement M minutes reste dans la fenêtre.

**R2 — réussite après au moins N échecs, même compte et même IP, en M minutes.** Pour chaque couple (compte, IP), on mémorise les dates des échecs. À chaque réussite, on compte les échecs des M minutes précédentes : si on en a au moins N → alerte. Après une réussite, le compteur du couple repart à zéro.

N et M sont lus dans `config.json` : on change un seuil sans toucher au code.

## 5. Absence de doublons

L'identifiant d'une alerte est **déterministe**. Pour R1, on prend la règle, l'IP et la date du premier échec ; pour R2, la règle, le compte, l'IP et la date de la réussite. On en calcule une empreinte SHA-1, ce qui donne par exemple `R1-79bb6e4782`. Relancer l'analyse sur les mêmes journaux redonne les mêmes identifiants. `ajouter_alertes()` ignore les alertes déjà connues, et `creer_incident()` refuse un 2e incident pour la même alerte.

On ne supprime pas les lignes de log identiques : deux échecs à la même seconde peuvent être deux vraies tentatives. On déduplique donc les **alertes**, pas les événements. Seule exception : un même fichier donné deux fois n'est lu qu'une fois.

## 6. Incidents et persistance (F4, F5)

- Cycle : `OPEN → IN_PROGRESS → RESOLVED`, défini dans le dictionnaire `TRANSITIONS`. Toute autre transition est refusée, et un identifiant inconnu ne crée jamais d'incident.
- Chaque incident garde sa date de création, sa date de modification et un historique des changements de statut.
- La base (alertes et incidents) est rechargée au démarrage et sauvegardée après chaque modification. L'écriture passe par un fichier `.tmp` renommé ensuite (`os.replace`), donc un arrêt brutal ne corrompt pas le fichier. Un fichier abîmé est copié en `incidents.json.corrompu-<date>` avant de repartir d'une base vide.

## 7. Choix techniques et limites

- **Bibliothèque standard uniquement** (Python 3.11+), aucune installation nécessaire.
- **Dictionnaires plutôt que classes** : plus simples à lire et directement sauvegardables en JSON.
- **CSV avec `;` en UTF-8 avec BOM**, pour qu'il s'ouvre correctement dans Excel en français.
- **Tests** : 34 tests `unittest` et un plan de 17 cas (`docs/PLAN_DE_TESTS.md`).
- **Limites** : pas de contrôle TCP réel ; fuseaux horaires ignorés ; l'année des lignes syslog est fixée dans la configuration ; des lignes identiques présentes dans deux fichiers différents sont comptées deux fois.
