"""
supervision.py — F2 : supervision simulée des services.

Rôle : lire un fichier de scénarios qui dit, pour chaque service,
s'il était UP, DOWN ou ERROR à une date donnée, puis faire :
- un bilan par machine ;
- un bilan global.

AUCUN accès réseau : tout vient du fichier de scénarios.
On peut donc changer ce fichier sans toucher au code.

Un résultat de scénario ressemble à ça :
{"date": "2026-11-30T09:00:00", "machine": "SRV-WEB-01", "port": 80, "statut": "UP", "message": "..."}
"""

# COMMENT LIRE CE FICHIER :
# 1) charger_scenarios() lit le fichier JSON des résultats simulés et vérifie chaque résultat
#    (date, machine, port, statut) ; un résultat faux est noté en anomalie et on continue.
# 2) superviser() croise ces résultats avec les machines de l'inventaire : pour chaque service
#    elle garde le résultat le plus récent, compte les UP / DOWN / ERROR et calcule la disponibilité.
# 3) pourcentage() fait le calcul du % sans jamais planter sur une division par zéro.

# On réutilise la vérification de port de l'inventaire pour avoir exactement la même règle (1 à 65535).
from .inventory import convertir_port
# Outils communs : erreur "données illisibles", gestion des dates et lecture du JSON.
from .outils import ErreurDonnees, date_en_texte, lire_date, lire_json, maintenant

# Les trois statuts possibles pour un service dans un scénario.
STATUTS = ("UP", "DOWN", "ERROR")


def pourcentage(partie, total):
    """Calcule un pourcentage sans jamais diviser par zéro."""
    # Machine sans aucun service : diviser par 0 ferait planter Python (ZeroDivisionError),
    # donc on renvoie 0 % directement.
    if total == 0:
        return 0.0
    # Règle de trois classique, arrondie à 1 chiffre après la virgule (ex : 66.7).
    return round(100 * partie / total, 1)


def charger_scenarios(chemin):
    """Lit le fichier de scénarios et vérifie chaque résultat.

    Renvoie (resultats_valides, anomalies).
    Un résultat invalide est ignoré et noté, le reste continue.
    """
    donnees = lire_json(chemin)  # lecture du fichier (erreur claire s'il est absent ou mal formé)
    # On accepte aussi le format {"resultats": [...]} : on va chercher la liste à l'intérieur.
    if isinstance(donnees, dict):
        donnees = donnees.get("resultats")  # None si la clé n'existe pas (attrapé juste en dessous)
    # Sans liste, impossible de continuer : on arrête avec un message qui explique le format attendu.
    if not isinstance(donnees, list):
        raise ErreurDonnees(f"{chemin} doit contenir une liste de résultats (ou {{\"resultats\": [...]}}).")

    resultats, anomalies = [], []  # résultats corrects d'un côté, problèmes de l'autre
    # On numérote chaque résultat (à partir de 1) pour indiquer lequel pose problème.
    for numero, brut in enumerate(donnees, start=1):
        erreurs = []  # les erreurs trouvées pour CE résultat
        # Un résultat doit être un dictionnaire ; sinon on le note et on passe au suivant.
        if not isinstance(brut, dict):
            anomalies.append({"source": "scenarios", "enregistrement": numero, "erreurs": ["n'est pas un objet {...}"]})
            continue  # on ne s'arrête pas : on traite le résultat suivant

        # On repère les champs obligatoires absents ou vides.
        manquants = [c for c in ("date", "machine", "port", "statut") if brut.get(c) in (None, "")]
        if manquants:  # s'il manque un champ, inutile de vérifier les valeurs
            erreurs.append(f"champ manquant : {', '.join(manquants)}")
        else:  # tous les champs sont là : on vérifie leur contenu
            try:  # on essaie de lire la date puis de la remettre au format unique du projet
                date = date_en_texte(lire_date(brut["date"]))
            except ValueError:  # lire_date lève ValueError si le texte n'est pas une vraie date
                erreurs.append(f"date invalide : {brut['date']}")
            port = convertir_port(brut["port"])  # même règle que l'inventaire : 1 à 65535
            if port is None:  # port refusé
                erreurs.append(f"port invalide : {brut['port']}")
            statut = str(brut["statut"]).strip().upper()  # en majuscules pour accepter "up" ou "Up"
            if statut not in STATUTS:  # seulement UP, DOWN ou ERROR
                erreurs.append(f"statut inconnu : {brut['statut']} (attendu : UP, DOWN ou ERROR)")

        # S'il y a eu au moins une erreur, le résultat est mis de côté et on continue la boucle.
        if erreurs:
            anomalies.append({"source": "scenarios", "enregistrement": numero, "erreurs": erreurs})
            continue

        # Résultat correct : on le garde sous une forme propre et homogène.
        resultats.append({
            "date": date,  # date au format "AAAA-MM-JJTHH:MM:SS" (se compare comme un texte)
            "machine": str(brut["machine"]).strip(),  # identifiant de la machine
            "port": port,  # port en entier
            "statut": statut,  # UP, DOWN ou ERROR
            "message": str(brut.get("message", "")),  # message facultatif ("" s'il n'y en a pas)
        })
    return resultats, anomalies  # les deux listes sont renvoyées au programme principal


def superviser(machines, resultats):
    """Croise l'inventaire et les résultats pour faire les bilans.

    Pour chaque service de chaque machine, on prend le résultat LE PLUS
    RÉCENT du scénario. Un service sans aucun résultat est mis en ERROR :
    on ne peut pas affirmer qu'il fonctionne.
    Le traitement continue toujours pour les autres services.
    """
    # 1) Le résultat le plus récent pour chaque couple (machine, port)
    # Dictionnaire : clé (machine, port) -> dernier résultat connu pour ce service.
    dernier_resultat = {}
    for resultat in resultats:  # on parcourt tous les résultats valides du scénario
        cle = (resultat["machine"], resultat["port"])  # un service = une machine + un port
        # On garde ce résultat si c'est le premier vu pour ce service, ou s'il est plus récent.
        # Les dates ont toutes le même format "AAAA-MM-JJTHH:MM:SS", donc comparer les textes
        # revient à comparer les dates ; ">=" fait gagner le dernier du fichier en cas d'égalité.
        if cle not in dernier_resultat or resultat["date"] >= dernier_resultat[cle]["date"]:
            dernier_resultat[cle] = resultat  # on remplace par le résultat plus récent

    # 2) Bilan service par service, machine par machine
    lignes = []  # une ligne par service, pour le tableau détaillé du rapport
    par_machine = {}  # bilan résumé pour chaque machine
    total_global = {"UP": 0, "DOWN": 0, "ERROR": 0}  # compteurs pour tout le parc

    for machine in machines:  # on passe chaque machine valide de l'inventaire
        compteur = {"UP": 0, "DOWN": 0, "ERROR": 0}  # compteurs remis à zéro pour cette machine
        for service in machine["services"]:  # puis chacun de ses services
            # On cherche le dernier résultat de ce service ; .get() renvoie None s'il n'y en a pas.
            resultat = dernier_resultat.get((machine["id"], service["port"]))
            # Aucun résultat : on met ERROR par prudence, car on ne peut pas dire que le service marche.
            if resultat is None:
                statut, date, message = "ERROR", "", "aucun résultat dans le scénario"
            else:  # sinon on reprend les informations du dernier résultat
                statut, date, message = resultat["statut"], resultat["date"], resultat["message"]
            compteur[statut] += 1  # +1 dans le compteur de la machine
            total_global[statut] += 1  # +1 dans le compteur global
            # On ajoute une ligne détaillée pour ce service (utilisée pour l'affichage et l'export).
            lignes.append({
                "machine": machine["id"],
                "nom": machine["nom"],
                "ip": machine["ip"],
                "environnement": machine["environnement"],
                "service": service["nom"],
                "port": service["port"],
                "statut": statut,
                "date_resultat": date,  # vide si aucun résultat
                "message": message,
            })
        nb_services = sum(compteur.values())  # nombre total de services de la machine
        # Bilan de la machine : les compteurs, le total et le % de services UP.
        par_machine[machine["id"]] = {
            "nom": machine["nom"],
            **compteur,  # "**" recopie les clés UP, DOWN et ERROR dans ce dictionnaire
            "total": nb_services,
            # Disponibilité = services UP / total ; pourcentage() gère le cas total = 0.
            "disponibilite": pourcentage(compteur["UP"], nb_services),
        }

    # 3) Résultats qui ne correspondent à aucun service de l'inventaire
    anomalies = []  # résultats du scénario qu'on n'a pas pu rattacher à un service
    # Ensemble de tous les couples (machine, port) déclarés dans l'inventaire.
    services_connus = {(m["id"], s["port"]) for m in machines for s in m["services"]}
    for resultat in resultats:  # on revérifie chaque résultat du scénario
        # Un résultat pour une machine ou un port inconnu est signalé (souvent une faute de frappe).
        if (resultat["machine"], resultat["port"]) not in services_connus:
            anomalies.append({
                "source": "scenarios",
                "erreurs": [f"résultat ignoré : {resultat['machine']} port {resultat['port']} absent de l'inventaire"],
            })

    nb_total = sum(total_global.values())  # nombre total de services supervisés
    # On renvoie tout le bilan dans un seul dictionnaire, prêt pour l'affichage et les rapports.
    return {
        "date": maintenant(),  # date à laquelle le bilan a été fait
        "lignes": lignes,  # détail service par service
        "par_machine": par_machine,  # résumé par machine
        # Bilan global : compteurs + total + disponibilité de tout le parc (sans division par zéro).
        "global": {**total_global, "total": nb_total, "disponibilite": pourcentage(total_global["UP"], nb_total)},
        "anomalies": anomalies,  # résultats qui ne correspondent à rien
    }
