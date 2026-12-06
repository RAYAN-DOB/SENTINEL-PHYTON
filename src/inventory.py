"""F1 - Inventaire : charger les machines et rejeter celles qui sont invalides."""
from src.fichiers import ErreurFichier, lire_json

# les 5 informations obligatoires d'une machine
CHAMPS = ["id", "nom", "ip", "environnement", "services"]


def ip_valide(ip):
    """Vrai si ip ressemble à 4 nombres entre 0 et 255 séparés par des points."""
    # "10.0.0.1" -> ["10", "0", "0", "1"] : il faut 4 nombres entre 0 et 255
    morceaux = str(ip).split(".")
    if len(morceaux) != 4:
        return False
    for m in morceaux:
        if not m.isdigit() or int(m) > 255:
            return False
    return True


def port_valide(port):
    """Vrai si port est un entier entre 1 et 65535."""
    return isinstance(port, int) and 1 <= port <= 65535


def verifier_machine(machine, ids_vus):
    """Renvoie None si la machine est correcte, sinon un texte qui explique le problème."""
    if not isinstance(machine, dict):
        return "ce n'est pas une machine { ... }"
    # on vérifie dans l'ordre ; au premier problème, on renvoie la raison
    for champ in CHAMPS:
        if champ not in machine or machine[champ] in ("", None):
            return "champ manquant : " + champ
    if machine["id"] in ids_vus:
        return "identifiant dupliqué : " + machine["id"]
    if not ip_valide(machine["ip"]):
        return "adresse IP invalide : " + str(machine["ip"])
    if machine["environnement"] not in ("production", "test"):
        return "environnement inconnu : " + str(machine["environnement"])
    if not isinstance(machine["services"], list):
        return "services doit être une liste"
    for service in machine["services"]:
        if not port_valide(service.get("port")):
            return f"port invalide pour {service.get('nom')} : {service.get('port')}"
        if "nom" not in service or "delai" not in service:
            return "service incomplet (nom, port et delai obligatoires)"
    # aucun problème trouvé
    return None


def charger_inventaire(chemin):
    """Renvoie (machines_valides, anomalies). Une machine invalide n'arrête pas le reste."""
    machines = lire_json(chemin)
    if not isinstance(machines, list):
        raise ErreurFichier("l'inventaire doit être une liste [ ... ] de machines")
    valides = []
    anomalies = []
    ids_vus = []          # ids déjà acceptés, pour repérer les doublons
    for machine in machines:
        probleme = verifier_machine(machine, ids_vus)
        if probleme is None:
            valides.append(machine)
            ids_vus.append(machine["id"])
        else:
            # machine fausse : mise de côté avec la raison, et on continue
            anomalies.append(f"machine {machine.get('id', '?') if isinstance(machine, dict) else '?'} rejetée : {probleme}")
    return valides, anomalies


def filtrer(machines, environnement):
    """Garde seulement les machines d'un environnement (production ou test)."""
    return [m for m in machines if m["environnement"] == environnement]
