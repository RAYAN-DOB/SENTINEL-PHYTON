# Fiche oral — ASSR Sentinel (20 min)

## Qui fait quoi
| Qui | Fichiers | Diapo | Démo (menu : `python main.py`) |
|---|---|---|---|
| **Rayan** (élève 4) | `main.py`, `fichiers.py`, `config.json`, tests | 1. Présentation + 2. Architecture | — |
| **Ayman** (élève 1) | `inventory.py`, `supervision.py` | 3. Machines et services | options **1** et **2** : 4 machines rejetées, https DOWN, 50 % |
| **Farhan** (élève 3) | `logs.py` | 4. Logs, R1, R2 | option **3** deux fois : la 2e fois « 0 nouvelle » |
| **Dheeran** (élève 2) | `incidents.py`, `rapports.py` | 5. Incidents | option **4** : RESOLVED refusé, IN_PROGRESS accepté ; option **5** |
| **Rayan** | | 6. Bilan | `python -m unittest -v` + changer un seuil dans `config.json` |

Chacun a sa fiche détaillée dans `docs/fiches/`. **Lisez aussi celles des autres** : le prof peut demander à n'importe qui d'expliquer n'importe quelle partie.

Avant de commencer : supprimer `data/incidents.json` pour repartir de zéro.

## Les 3 phrases à retenir
1. **Une donnée fausse ne bloque jamais le programme** : elle est ignorée et notée dans les anomalies.
2. **Les règles regardent les dates, pas l'ordre des lignes** : on trie les événements par date.
3. **Pas de doublon** : l'id d'une alerte est fabriqué avec son contenu (règle + IP + date), donc relancer l'analyse ne crée rien de nouveau.

## 10 questions probables
| Question | Réponse courte |
|---|---|
| Pourquoi plusieurs fichiers ? | Un fichier = un rôle. Plus facile à tester et à se partager à 4. |
| Une IP invalide ? | La machine est rejetée, notée dans les anomalies, les autres continuent. |
| Un service sans résultat ? | Statut ERROR, on passe au suivant. |
| Lignes de logs cassées ? | Comptées dans « non reconnues », pas supprimées en silence. |
| R1 ? | Au moins N échecs de la même IP en M minutes. |
| R2 ? | Une connexion réussie après au moins N échecs, même compte et même IP. |
| Changer un seuil ? | Dans `config.json`, sans toucher au code. |
| OPEN → RESOLVED ? | Refusé : il faut passer par IN_PROGRESS (dictionnaire `TRANSITIONS`). |
| On redémarre, on perd tout ? | Non : sauvegarde dans `data/incidents.json`, relu au démarrage. |
| Vous avez utilisé l'IA ? | Oui, c'est déclaré dans l'annexe. Puis expliquer son module pour montrer qu'on le comprend. |

## Expliquer un test (par cœur)
`test_r1_hors_fenetre_pas_d_alerte` : 5 échecs à 10:00, 10:06, 10:12, 10:18, 10:24. Seuil 5 en 10 min. On attend **aucune alerte**, car il n'y a jamais plus de 2 échecs dans 10 minutes. Ça prouve qu'on compte dans une fenêtre de temps, pas le total.

## Modifications en direct (à refaire seuls avant)
- **Changer un seuil** : `config.json` → `"R1": {"seuil": 3, "minutes": 15}` → relancer.
- **Autoriser la réouverture** : dans `src/incidents.py`, ajouter `"RESOLVED": "OPEN"` dans `TRANSITIONS`.
- **CSV avec des virgules** : dans `src/rapports.py`, `delimiter=";"` → `delimiter=","`.
- **Ajouter une règle R3 (une IP essaie plusieurs comptes)** : à la fin de `src/logs.py` :
```python
def regle_r3(evenements, seuil):
    """R3 : une IP essaie au moins 'seuil' comptes différents."""
    comptes_par_ip = {}
    for e in evenements:
        if e["type"] == "ECHEC":
            comptes_par_ip.setdefault(e["ip"], set()).add(e["compte"])
    alertes = []
    for ip, comptes in comptes_par_ip.items():
        if len(comptes) >= seuil:
            alertes.append({"id": f"R3-{ip}", "regle": "R3", "date": "", "ip": ip, "gravite": "HAUTE",
                            "description": f"{ip} a essayé {len(comptes)} comptes différents"})
    return alertes
```
puis dans `main.py`, après la ligne `alertes += logs.regle_r2(...)` : `alertes += logs.regle_r3(evenements, 3)`. *(Testé : alerte sur 203.0.113.10.)*

## Git (2 points)
Chacun commite son fichier avec son compte : `git add src/logs.py` puis `git commit -m "Règles R1 R2"`, etc.
