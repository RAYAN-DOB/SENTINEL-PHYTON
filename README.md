# ASSR Sentinel

Programme Python en ligne de commande qui :
1. charge un inventaire de machines et rejette les machines invalides ;
2. fait une supervision **simulée** des services (UP / DOWN / ERROR) ;
3. analyse des journaux SSH et détecte les attaques (règles R1 et R2) ;
4. gère les incidents (OPEN → IN_PROGRESS → RESOLVED) ;
5. sauvegarde les incidents et exporte des rapports CSV, JSON et TXT.

Équipe : Ayman (inventaire, supervision), Dheeran (incidents, rapports), Farhan AHMEAD (logs SSH, détection), Rayan (menu, configuration, tests).

## Prérequis
Python 3.11 ou plus. Rien à installer : seulement la bibliothèque standard. Pas besoin d'Internet.

## Lancer le programme
```bash
python main.py                         # menu
python main.py tout                    # tout faire d'un coup
python main.py --config config_test.json tout   # autres seuils, sans changer le code
python -m unittest -v                  # lancer les 15 tests
```
Sous Linux ou macOS, écrire `python3` au lieu de `python`.

## Configuration (config.json)
```json
{
  "inventaire": "data/inventaire.json",
  "scenarios": "data/scenarios.json",
  "logs": ["data/auth.log", "data/auth_syslog.log"],
  "incidents": "data/incidents.json",
  "sortie": "out",
  "annee_logs": 2026,
  "regles": { "R1": {"seuil": 5, "minutes": 10}, "R2": {"seuil": 3, "minutes": 10} }
}
```
Les chemins sont relatifs au dossier où l'on lance le programme.

## Format des fichiers
- **Inventaire** : liste de `{"id", "nom", "ip", "environnement": "production" ou "test", "services": [{"nom", "port", "delai"}]}`
- **Scénarios** : liste de `{"date": "2026-12-01T09:00:00", "machine": "M01", "port": 22, "statut": "UP"}`
- **Logs SSH** : `2026-12-01T10:00:05 srv sshd[1]: Failed password for root from 1.2.3.4 port 1 ssh2` ou `Dec  1 10:00:05 srv sshd[1]: ...`

## Fichiers produits (dossier out/)
`supervision.csv`, `alertes_incidents.json`, `resume.txt`.
Les incidents sont sauvegardés dans `data/incidents.json`. Pour repartir de zéro, supprimer ce fichier.

## Limites connues
- Inventaire en JSON seulement (pas de CSV).
- Pas de vrai test réseau : supervision simulée uniquement.
- Les logs au format syslog n'ont pas d'année : elle est prise dans `annee_logs`.
- Les lignes « Invalid user » ne comptent pas comme échec (sinon le même essai compterait deux fois).

## Organisation du code
```
main.py            menu, enchaîne les étapes
src/fichiers.py    lire/écrire du JSON, charger la config
src/inventory.py   F1 inventaire
src/supervision.py F2 supervision
src/logs.py        F3 lecture des logs + règles R1 et R2
src/incidents.py   F4/F5 alertes, incidents, sauvegarde
src/rapports.py    F5 rapports
tests/             15 tests automatiques
docs/              documentation
```
