# ASSR Sentinel

Application Python en ligne de commande pour :
- **valider un inventaire** de machines (JSON ou CSV) ;
- **superviser** les services de ces machines **en mode simulé** (sans réseau) ;
- **analyser des journaux SSH** et détecter les attaques (règles R1 et R2) ;
- **suivre les incidents** (OPEN → IN_PROGRESS → RESOLVED), sauvegardés entre deux lancements ;
- **exporter des rapports** CSV, JSON et TXT.

Projet de synthèse — Licence professionnelle ASSR — équipe de 3.

---

## 1. Prérequis

- **Python 3.11 ou plus récent** (`python --version` pour vérifier).
- **Aucune bibliothèque externe** : uniquement la bibliothèque standard (json, csv, pathlib, argparse, datetime, re, hashlib, logging, unittest…).
- Fonctionne sous **Windows, Linux et macOS**. Aucun accès Internet ni réseau n'est nécessaire.

## 2. Installation

```bash
git clone https://github.com/RAYAN-DOB/SENTINEL-PHYTON.git
cd SENTINEL-PHYTON
python main.py --help
```
Sous Windows, si `python` n'est pas reconnu, utiliser `py` à la place.

**Code commenté ligne par ligne** : chaque fichier commence par un bloc
`# COMMENT LIRE CE FICHIER :`, puis chaque ligne est expliquée par un commentaire `#`.
En Python, les commentaires commencent par `#`, et non par `//` comme en Java ou en C.

## 3. Utilisation

### Menu interactif
```bash
python main.py
```
```
1. Charger et valider l'inventaire
2. Exécuter une supervision simulée
3. Analyser les journaux SSH
4. Consulter et mettre à jour les incidents
5. Exporter les rapports
6. Afficher le résumé
0. Quitter
```
Le menu 4 contient un sous-menu : lister les alertes, lister les incidents, voir un incident, convertir une alerte (ou toutes) en incident, changer le statut.

### Mode automatique (tout enchaîner, pratique pour la démo)
```bash
python main.py --auto
```

### Interface graphique (extension facultative)
```bash
python interface.py
```
Une fenêtre reprend les entrées du menu sous forme de boutons.
Elle s'ajoute au menu en console, qui reste l'interface obligatoire.

- **Tableau de bord** : services UP, services en panne, alertes, incidents ouverts.
- **Bouton « Tout lancer (démo) »** : enchaîne toute la démonstration.
- **Seuil R1 modifiable** : on change le seuil et on réanalyse, sans toucher au code.
- **Incidents** : conversion des alertes en incidents et changement de statut.

Elle n'utilise que `tkinter`, fourni avec Python : il n'y a rien à installer.

### Utiliser d'autres fichiers sans toucher au code
```bash
python main.py --config autre_config.json
python main.py --inventaire nouvel_inventaire.json --journaux logs1.log logs2.log --scenarios scen.json
python main.py --sortie rapports_demo --incidents rapports_demo/incidents.json
```
Les options de la ligne de commande remplacent celles de `config.json`.

### Codes de sortie
| Code | Signification |
|---|---|
| 0 | tout s'est bien passé |
| 1 | erreur de données : fichier introuvable, JSON invalide, configuration incorrecte |
| 130 | arrêt par Ctrl+C (les incidents déjà sauvegardés sont conservés) |

## 4. Configuration (`config.json`)

```json
{
  "fichiers": {
    "inventaire": "data/inventaire.json",
    "scenarios": "data/scenarios.json",
    "journaux": ["data/auth.log", "data/auth_iso.log"],
    "incidents": "out/incidents.json",
    "dossier_sortie": "out"
  },
  "regles": {
    "R1": {"actif": true, "nb_echecs": 5, "fenetre_minutes": 10, "gravite": "MOYENNE"},
    "R2": {"actif": true, "nb_echecs": 3, "fenetre_minutes": 10, "gravite": "HAUTE"}
  },
  "options": {
    "annee_journaux": 2026,
    "creer_incidents_automatiquement": false
  }
}
```
- **Chemins** : un chemin relatif est cherché d'abord à côté de `config.json`, puis depuis le dossier où l'on lance le programme.
- **R1** : alerte si une IP fait `nb_echecs` échecs en `fenetre_minutes` minutes.
- **R2** : alerte si une connexion réussit après au moins `nb_echecs` échecs (même compte, même IP) dans les `fenetre_minutes` minutes précédentes.
- **gravite** : BASSE, MOYENNE, HAUTE ou CRITIQUE.
- **annee_journaux** : les lignes au format `Nov 30 10:01:02` n'ont pas d'année ; on prend celle-ci (`null` = année en cours).
- **creer_incidents_automatiquement** : si `true`, chaque nouvelle alerte devient tout de suite un incident.
- Une clé absente prend sa valeur par défaut ; une valeur incorrecte (ex. `nb_echecs: 0`) est refusée avec un message clair.

## 5. Formats des fichiers de données

### Inventaire JSON (`data/inventaire.json`)
Une liste (ou `{"machines": [...]}`) de machines :
```json
{"id": "SRV-WEB-01", "nom": "srv-web", "ip": "192.168.10.10", "environnement": "production",
 "services": [{"nom": "ssh", "port": 22, "delai": 3}]}
```
- `environnement` : `production` ou `test` ; `port` : 1 à 65535 ; `delai` : délai maximal en secondes (> 0).

### Inventaire CSV (`data/inventaire.csv`)
```
id;nom;ip;environnement;services
SRV-WEB-01;srv-web;192.168.10.10;production;ssh:22:3|http:80:2
```
Services au format `nom:port:délai`, séparés par `|`. Séparateur de colonnes `;` ou `,` (détecté automatiquement).

### Scénarios de supervision (`data/scenarios.json`)
```json
{"resultats": [
  {"date": "2026-11-30T09:00:00", "machine": "SRV-WEB-01", "port": 80, "statut": "DOWN", "message": "connexion refusée"}
]}
```
`statut` : UP, DOWN ou ERROR. `machine` = l'`id` de la machine dans l'inventaire. `message` facultatif.

### Journaux SSH (`data/*.log`)
Deux formats de date acceptés en début de ligne :
```
Nov 30 08:10:00 srv-web sshd[1020]: Failed password for root from 203.0.113.10 port 40001 ssh2
2026-11-30T10:04:00+01:00 srv-bdd sshd[2014]: Accepted password for admin from 198.51.100.7 port 42004 ssh2
```
Événements reconnus : `Failed password|publickey for [invalid user] <compte> from <ip>` (échec) et `Accepted password|publickey for <compte> from <ip>` (réussite). Toutes les autres lignes sont **comptées** comme non reconnues.

## 6. Rapports produits (dossier `out/`)

| Fichier | Contenu |
|---|---|
| `supervision.csv` | un service par ligne : machine, IP, service, port, statut, date, message (séparateur `;`) |
| `alertes_incidents.json` | toutes les alertes et tous les incidents, avec le nombre d'incidents par statut |
| `resume.txt` | services indisponibles, IP suspectes, incidents ouverts, anomalies |
| `incidents.json` | la sauvegarde des alertes et incidents (rechargée au démarrage) |
| `sentinel.log` | journal des actions du programme |

Des exemples générés par le logiciel sont dans **`out/exemples/`**.

## 7. Tests

```bash
python -m unittest discover -s tests -v
```
34 tests automatisés (inventaire, supervision, journaux et règles R1/R2, incidents, persistance, rapports, configuration). Le plan de tests complet est dans `docs/PLAN_DE_TESTS.md`.

### Scénarios de démonstration fournis
| Commande | Ce qu'on montre |
|---|---|
| `python main.py --auto` | chaîne complète : 5 anomalies d'inventaire, bilan de supervision, 1 alerte R1, 1 alerte R2 |
| relancer `python main.py --auto` | « 0 nouvelle alerte, 2 déjà connues » : pas de doublon |
| `python main.py --config data/cas_limites/config_seuils_bas.json --auto` | seuils changés dans le JSON → plus d'alertes, sans modifier le code |
| `python main.py --config data/cas_limites/config_inventaire_vide.json --auto` | inventaire vide + journal vide : pas de plantage, bilan à zéro |
| `python main.py --config data/cas_limites/config_json_casse.json` | JSON invalide : message clair, code de sortie 1 |
| `python main.py --inventaire data/inventaire.csv --auto` | inventaire au format CSV |

## 8. Organisation du code

```
SENTINEL-PHYTON/
├── main.py              menu, mode --auto, arguments, codes de sortie
├── interface.py         interface graphique tkinter (facultative, réutilise main.py)
├── config.json          seuils, chemins, options
├── src/
│   ├── outils.py        erreurs, JSON, dates, IP, configuration
│   ├── inventory.py     F1 inventaire
│   ├── supervision.py   F2 supervision simulée
│   ├── logs.py          F3 journaux SSH, règles R1/R2
│   ├── incidents.py     F4 alertes/incidents + sauvegarde JSON
│   └── rapports.py      F5 exports CSV/JSON/TXT et résumé
├── data/                données fictives (+ data/cas_limites/)
├── tests/               tests unittest
├── out/                 rapports générés (out/exemples/ = exemples livrés)
└── docs/                documentation technique, plan de tests, journal d'équipe, annexe IA
```

## 9. Limites connues

- **Pas de contrôle TCP réel** : seule la supervision simulée est implémentée (extension facultative non réalisée).
- Les dates des journaux sont considérées en **heure locale** ; un fuseau horaire (`+01:00`, `Z`) est lu mais ignoré.
- Le format syslog n'a pas d'année : on utilise `options.annee_journaux`. Un journal à cheval sur le 31 décembre serait mal daté.
- Seules les lignes `Failed …` et `Accepted …` d'OpenSSH sont des événements ; les autres (`Invalid user`, `Connection closed`, PAM…) sont comptées comme non reconnues.
- Les **mêmes lignes copiées dans deux fichiers différents** seraient comptées deux fois (un même fichier donné deux fois n'est lu qu'une fois).
- Un fichier `incidents.json` abîmé est copié (`incidents.json.corrompu-<date>`) puis le programme repart d'une base vide.

## 10. Équipe

| Membre | Partie principale |
|---|---|
| Élève 1 | inventaire (F1), supervision (F2), README, plan de tests |
| Élève 2 | incidents (F4), rapports et sauvegarde (F5), menu (F6), diapos |
| Élève 3 | journaux SSH et règles R1/R2 (F3), documentation technique |
