# Annexe de transparence — Utilisation de l'IA générative

## Outils utilisés
- Claude (Anthropic), via claude.ai et Claude Code — novembre et décembre 2026.
- ChatGPT (OpenAI) — décembre 2026, pour s'entraîner à l'oral.

## Types d'aide reçue
- Génération d'une proposition d'architecture et de code à partir du cahier des charges, puis d'une version simplifiée à notre demande.
- Données fictives de démonstration, tests `unittest` et brouillons de documentation (README, plan de tests, ce journal).
- Commentaires ligne par ligne dans le code, pour que chacun puisse expliquer chaque ligne.
- Débogage : la perte de l'heure avec le format des logs fournis sur Learn.
- Explications des notions : fenêtre glissante, `datetime`/`timedelta`, exceptions, `unittest`, `argparse`.
- Préparation de l'oral : questions possibles du professeur, exercices de modification en direct.

## Exemples de prompts
- « Faire du code simple à expliquer, avec un résultat simple à montrer. »
- « Explique chaque ligne du code avec des commentaires. »
- « Vérifie la version simple de Faran avec les logs du prof. »
- « Sois mon coach et mon professeur : pose-moi une question à la fois sur mon code et note ma réponse. »

## Vérifications réalisées
- ☑ Tests relancés sur nos machines : `python -m unittest -v` → 16 tests OK (06/12/2026, Python 3.13).
- ☑ Démo complète exécutée (`python main.py tout`) et menu testé à la main (choix invalide, relance sans doublon).
- ☑ Essai avec des données inédites : les fichiers `auth.log` et `machines.csv` fournis sur Learn. Cet essai a révélé la perte de l'heure, corrigée ensuite.
- ☑ Essai avec d'autres seuils (`config_test.json` : 7 alertes au lieu de 3) et avec une configuration absente (message d'erreur, code 2).
- ☑ Vérification que les commentaires ajoutés ne changent pas le code (même comportement, mêmes résultats de tests).

## Ce que l'équipe a modifié ou décidé elle-même
- Le choix de la version simplifiée plutôt que la première version, trop longue à défendre à l'oral.
- La répartition des modules et des diapositives entre les 4 membres.
- La correction du format de date des logs, après le test avec les données du prof.
- Chaque membre reste responsable d'expliquer n'importe quelle partie du code, y compris celles proposées par l'IA.
