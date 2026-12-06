"""F1 - Inventaire : charger les machines et rejeter celles qui sont invalides."""
# FONCTIONNALITÉ F1 : lire la liste des machines, vérifier chaque fiche,
# garder les bonnes et mettre de côté les mauvaises AVEC LA RAISON, sans jamais
# arrêter le programme.

# on réutilise la lecture JSON et notre type d'erreur
from src.fichiers import ErreurFichier, lire_json

# les 5 informations obligatoires pour chaque machine
CHAMPS = ["id", "nom", "ip", "environnement", "services"]


def ip_valide(ip):
    """Vrai si ip ressemble à 4 nombres entre 0 et 255 séparés par des points."""
    # on coupe l'IP aux points : "10.0.0.1" -> ["10", "0", "0", "1"]
    morceaux = str(ip).split(".")
    # une IPv4 a exactement 4 morceaux
    if len(morceaux) != 4:
        # sinon elle est fausse
        return False
    # on vérifie chaque morceau un par un
    for m in morceaux:
        # il doit être fait de chiffres, et ne pas dépasser 255 ("300" est refusé)
        if not m.isdigit() or int(m) > 255:
            # un seul morceau faux suffit pour refuser l'IP
            return False
    # les 4 morceaux sont bons : l'IP est valide
    return True


def port_valide(port):
    """Vrai si port est un entier entre 1 et 65535."""
    # un port est un nombre entier entre 1 et 65535 (70000 est refusé)
    return isinstance(port, int) and 1 <= port <= 65535


def verifier_machine(machine, ids_vus):
    """Renvoie None si la machine est correcte, sinon un texte qui explique le problème."""
    # la fiche doit être un dictionnaire { ... }
    if not isinstance(machine, dict):
        return "ce n'est pas une machine { ... }"
    # on vérifie que chaque champ obligatoire est présent et non vide
    for champ in CHAMPS:
        # champ absent ou vide -> on s'arrête et on donne la raison
        if champ not in machine or machine[champ] in ("", None):
            return "champ manquant : " + champ
    # si cet identifiant a déjà été vu, c'est un doublon
    if machine["id"] in ids_vus:
        return "identifiant dupliqué : " + machine["id"]
    # l'adresse IP doit être valide
    if not ip_valide(machine["ip"]):
        return "adresse IP invalide : " + str(machine["ip"])
    # l'environnement doit être "production" ou "test"
    if machine["environnement"] not in ("production", "test"):
        return "environnement inconnu : " + str(machine["environnement"])
    # les services doivent être une liste [ ... ]
    if not isinstance(machine["services"], list):
        return "services doit être une liste"
    # on vérifie chaque service de la machine
    for service in machine["services"]:
        # le port du service doit être valide
        if not port_valide(service.get("port")):
            return f"port invalide pour {service.get('nom')} : {service.get('port')}"
        # le service doit avoir un nom et un délai
        if "nom" not in service or "delai" not in service:
            return "service incomplet (nom, port et delai obligatoires)"
    # aucun problème trouvé : None veut dire « machine correcte »
    return None


def charger_inventaire(chemin):
    """Renvoie (machines_valides, anomalies). Une machine invalide n'arrête pas le reste."""
    # on lit le fichier d'inventaire
    machines = lire_json(chemin)
    # le fichier doit contenir une liste de machines
    if not isinstance(machines, list):
        raise ErreurFichier("l'inventaire doit être une liste [ ... ] de machines")
    # ici on rangera les machines correctes
    valides = []
    # ici on rangera les raisons des rejets
    anomalies = []
    # ici on note les identifiants déjà acceptés (pour repérer les doublons)
    ids_vus = []
    # on vérifie les machines une par une
    for machine in machines:
        # None = correcte ; sinon un texte qui explique le problème
        probleme = verifier_machine(machine, ids_vus)
        # si la machine est correcte...
        if probleme is None:
            # ... on la garde
            valides.append(machine)
            # ... et on retient son id pour repérer un futur doublon
            ids_vus.append(machine["id"])
        # si elle est fausse...
        else:
            # ... on la met de côté avec la raison, ET LA BOUCLE CONTINUE (pas de plantage)
            anomalies.append(f"machine {machine.get('id', '?') if isinstance(machine, dict) else '?'} rejetée : {probleme}")
    # on renvoie les deux listes : les bonnes machines et les anomalies
    return valides, anomalies


def filtrer(machines, environnement):
    """Garde seulement les machines d'un environnement (production ou test)."""
    # on garde seulement les machines dont l'environnement correspond
    return [m for m in machines if m["environnement"] == environnement]
