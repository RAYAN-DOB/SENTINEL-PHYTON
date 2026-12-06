# Annexe de transparence — Utilisation de l'IA générative

> ⚠️ À COMPLÉTER ET ADAPTER par l'équipe. Elle doit dire la vérité : l'enseignant valorise l'honnêteté et vérifiera la compréhension à l'oral.

## Outils utilisés
- Claude (Anthropic), via claude.ai — date : décembre 2026.

## Types d'aide reçue
- Génération d'une proposition complète d'architecture et de code (modules `src/`, `main.py`), puis une version simplifiée à notre demande, des données fictives, des tests `unittest` et des brouillons de documentation à partir du cahier des charges.
- Explications des notions : expressions régulières, fenêtre glissante, `datetime`/`timedelta`, exceptions, `unittest`.
- Préparation de l'oral (questions possibles, exercices de modification en direct).

## Exemples de prompts
- « Voici le cahier des charges ASSR Sentinel, on est 4 débutants, fais-nous le projet complet et prépare l'oral. »
- « plus simple »
- *(Ajoutez vos autres prompts : questions d'explication, débogage...)*

## Vérifications réalisées par l'équipe
*(Cochez seulement ce que vous avez vraiment fait.)*
- ☐ Chaque membre a relu et peut expliquer son module ligne par ligne.
- ☐ Tests relancés sur nos machines (`python -m unittest discover -s tests -v`).
- ☐ Démo complète exécutée (`python main.py tout`) et menu testé à la main.
- ☐ Essai avec nos propres données modifiées (seuils, nouvelles lignes de logs, inventaire avec erreurs).
- ☐ Exercices de `FICHE_ORAL.md` refaits sans aide.
- ☐ Modifications apportées par l'équipe : *(à lister)*

## Ce que l'équipe a modifié ou décidé elle-même
*(À lister.)*
