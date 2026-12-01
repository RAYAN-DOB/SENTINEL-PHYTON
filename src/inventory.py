"""
inventory.py — F1 : inventaire des machines.

Rôle : lire la liste des machines (JSON ou CSV), vérifier chaque machine,
garder les machines correctes et noter les anomalies des autres,
SANS arrêter tout le traitement à la première erreur.

Une machine valide ressemble à ça :
{
  "id": "SRV-WEB-01",
  "nom": "srv-web",
  "ip": "192.168.10.10",
  "environnement": "production",       (production ou test)
  "services": [ {"nom": "ssh", "port": 22, "delai": 3}, ... ]
}
"""

# COMMENT LIRE CE FICHIER :
# 1) charger_inventaire() lit le fichier (JSON ou CSV) et le transforme en liste de dictionnaires.
# 2) valider_inventaire() vérifie chaque machine une par une avec valider_machine() et valider_services().
# 3) Une machine fausse (champ manquant, IP invalide, port hors 1-65535, id en double...) n'arrête pas
#    le programme : elle est mise de côté dans la liste des anomalies et on passe à la suivante.
# 4) filtrer_par_environnement() sert ensuite à ne garder que la production ou le test.

# Module standard pour lire les fichiers CSV (gère les guillemets, les séparateurs...).
import csv
# Path permet de manipuler les chemins de fichiers proprement (extension, existence...).
from pathlib import Path

# On réutilise nos outils communs : l'erreur "données illisibles", le test d'IP et la lecture JSON.
from .outils import ErreurDonnees, ip_valide, lire_json

# Les deux seuls environnements acceptés pour une machine.
ENVIRONNEMENTS = ("production", "test")
# Les champs qu'une machine DOIT avoir, sinon elle est rejetée.
CHAMPS_OBLIGATOIRES = ("id", "nom", "ip", "environnement", "services")
# Les champs qu'un service DOIT avoir (nom, port et délai d'attente).
CHAMPS_SERVICE = ("nom", "port", "delai")


# ---------------------------------------------------------------------------
# Lecture du fichier
# ---------------------------------------------------------------------------

# Fonction principale du module : c'est elle que le reste du programme appelle.
def charger_inventaire(chemin):
    """Lit l'inventaire (JSON ou CSV) puis le vérifie.

    Renvoie un tuple (machines_valides, anomalies).
    Lève ErreurDonnees si le fichier lui-même est illisible.
    """
    # On transforme le texte reçu en objet Path pour pouvoir lire son extension.
    chemin = Path(chemin)
    # On choisit la bonne méthode de lecture selon l'extension (.csv ou autre = JSON).
    if chemin.suffix.lower() == ".csv":
        enregistrements = _lire_csv(chemin)  # fichier CSV : lecture spéciale ligne par ligne
    else:  # sinon on considère que c'est du JSON
        enregistrements = _lire_json(chemin)  # lecture du JSON
    # Dans les deux cas on obtient la même liste de dictionnaires, qu'on envoie à la validation.
    return valider_inventaire(enregistrements)


# Le "_" au début du nom indique une fonction interne au module.
def _lire_json(chemin):
    """Lit un inventaire JSON : soit une liste, soit {"machines": [...]}."""
    # Lecture du fichier JSON (lire_json lève ErreurDonnees si le fichier est absent ou mal formé).
    donnees = lire_json(chemin)
    # On accepte aussi le format {"machines": [...]} : dans ce cas on récupère la liste à l'intérieur.
    if isinstance(donnees, dict) and "machines" in donnees:
        donnees = donnees["machines"]  # on garde seulement la liste des machines
    # Si on n'a toujours pas une liste, le fichier n'a pas le bon format : on arrête avec un message clair.
    if not isinstance(donnees, list):
        raise ErreurDonnees(f"{chemin} doit contenir une liste de machines (ou {{\"machines\": [...]}}).")
    return donnees  # la liste brute, pas encore vérifiée


def _lire_csv(chemin):
    """Lit un inventaire CSV.

    Colonnes attendues : id;nom;ip;environnement;services
    La colonne services s'écrit : ssh:22:3|http:80:2  (nom:port:délai, séparés par |)
    Le séparateur de colonnes peut être « ; » ou « , » (détecté tout seul).
    """
    # Si le fichier n'existe pas, on prévient tout de suite avec un message compréhensible.
    if not chemin.is_file():
        raise ErreurDonnees(f"Fichier introuvable : {chemin}")
    # "utf-8-sig" enlève le BOM qu'Excel ajoute parfois au début des fichiers CSV.
    with open(chemin, encoding="utf-8-sig", newline="") as fichier:
        texte = fichier.read()  # on lit tout le contenu du fichier d'un coup
    # Fichier vide (ou seulement des espaces) : pas de machine, on renvoie une liste vide.
    if not texte.strip():
        return []
    # On devine le séparateur en comptant les ";" et les "," dans la ligne d'en-tête.
    separateur = ";" if texte.splitlines()[0].count(";") >= texte.splitlines()[0].count(",") else ","
    # DictReader transforme chaque ligne en dictionnaire {nom_de_colonne: valeur}.
    lecteur = csv.DictReader(texte.splitlines(), delimiter=separateur)
    enregistrements = []  # liste qui va recevoir toutes les machines lues
    for ligne in lecteur:  # on parcourt chaque ligne du CSV (hors en-tête)
        # On nettoie les espaces autour des noms de colonnes et des valeurs (None devient "").
        enreg = {cle.strip(): (valeur or "").strip() for cle, valeur in ligne.items() if cle}
        # La colonne services est un texte "ssh:22:3|http:80:2" : on la transforme en vraie liste.
        enreg["services"] = _services_depuis_texte(enreg.get("services", ""))
        enregistrements.append(enreg)  # on ajoute la machine lue à la liste
    return enregistrements  # même format que pour le JSON


def _services_depuis_texte(texte):
    """Transforme « ssh:22:3|http:80:2 » en liste de services.

    Un morceau mal écrit est gardé tel quel : la validation le signalera.
    """
    services = []  # liste des services trouvés
    for morceau in texte.split("|"):  # chaque service est séparé par "|"
        morceau = morceau.strip()  # on enlève les espaces autour
        if not morceau:  # morceau vide (ex : "||") : on l'ignore
            continue
        parties = morceau.split(":")  # on découpe "ssh:22:3" en ["ssh", "22", "3"]
        if len(parties) == 3:  # format correct : nom, port, délai
            services.append({"nom": parties[0], "port": parties[1], "delai": parties[2]})
        else:  # format faux : on le garde marqué pour que la validation produise une anomalie
            services.append({"texte_invalide": morceau})
    return services  # liste de dictionnaires, vérifiée plus tard


# ---------------------------------------------------------------------------
# Vérifications
# ---------------------------------------------------------------------------

def _est_vide(valeur):
    """Un champ est considéré comme manquant s'il vaut None ou un texte vide."""
    # Vrai si la valeur est absente (None) ou si c'est un texte qui ne contient que des espaces.
    return valeur is None or (isinstance(valeur, str) and valeur.strip() == "")


def convertir_port(valeur):
    """Renvoie le port en entier s'il est valide (1 à 65535), sinon None.

    Accepte 22 ou "22". Refuse 22.5, "abc", True, 0, 70000...
    """
    # En Python True vaut 1 : on refuse explicitement les booléens pour ne pas accepter "port = True".
    if isinstance(valeur, bool):
        return None
    if isinstance(valeur, int):  # déjà un entier (cas du JSON) : on le garde
        port = valeur
    # Un texte qui ne contient que des chiffres (cas du CSV, ex : "22") est converti en entier.
    elif isinstance(valeur, str) and valeur.strip().isdigit():
        port = int(valeur.strip())
    else:  # tout le reste (22.5, "abc", liste...) est refusé
        return None
    # Un port TCP/UDP valide est compris entre 1 et 65535 ; en dehors on renvoie None.
    return port if 1 <= port <= 65535 else None


def convertir_delai(valeur):
    """Renvoie le délai (en secondes) s'il est un nombre > 0, sinon None."""
    if isinstance(valeur, bool):  # même piège que pour le port : True/False ne sont pas des délais
        return None
    try:  # on essaie de convertir en nombre décimal (accepte 3, "3", "2.5"...)
        delai = float(valeur)
    except (TypeError, ValueError):  # conversion impossible (ex : "abc" ou None)
        return None  # délai invalide
    # Un délai nul ou négatif n'a pas de sens : on le refuse.
    return delai if delai > 0 else None


def valider_services(services):
    """Vérifie la liste des services d'une machine.

    Renvoie (services_propres, erreurs).
    """
    # Si "services" n'est pas une liste, on ne peut rien vérifier : une seule erreur et liste vide.
    if not isinstance(services, list):
        return [], ["« services » doit être une liste"]
    propres, erreurs = [], []  # services corrects d'un côté, messages d'erreur de l'autre
    # enumerate(..., start=1) donne un numéro à chaque service pour des messages lisibles.
    for numero, service in enumerate(services, start=1):
        # Service qui n'est pas un dictionnaire, ou mal écrit dans le CSV : on note l'erreur.
        if not isinstance(service, dict) or "texte_invalide" in service:
            # Le message affiche le texte fautif (texte_invalide si dispo, sinon le service lui-même).
            erreurs.append(f"service n°{numero} mal écrit : {service.get('texte_invalide', service) if isinstance(service, dict) else service}")
            continue  # on passe au service suivant sans s'arrêter
        # On liste les champs obligatoires du service qui sont absents ou vides.
        manquants = [c for c in CHAMPS_SERVICE if _est_vide(service.get(c))]
        if manquants:  # au moins un champ manque
            erreurs.append(f"service n°{numero} : champ manquant ({', '.join(manquants)})")
            continue  # inutile de vérifier le reste de ce service
        port = convertir_port(service["port"])  # vérifie que le port est entre 1 et 65535
        if port is None:  # port refusé
            erreurs.append(f"service {service['nom']} : port invalide ({service['port']}), attendu 1 à 65535")
            continue
        delai = convertir_delai(service["delai"])  # vérifie que le délai est un nombre positif
        if delai is None:  # délai refusé
            erreurs.append(f"service {service['nom']} : délai invalide ({service['delai']})")
            continue
        # Tout est bon : on garde une version propre (nom nettoyé, port entier, délai en float).
        propres.append({"nom": str(service["nom"]).strip(), "port": port, "delai": delai})
    return propres, erreurs  # on renvoie les deux listes à valider_machine


def valider_machine(enreg):
    """Vérifie UNE machine.

    Renvoie (machine_propre, []) si tout va bien,
    ou (None, liste_des_erreurs) sinon.
    """
    # Une machine doit être un dictionnaire {...} ; sinon elle est rejetée directement.
    if not isinstance(enreg, dict):
        return None, ["l'enregistrement n'est pas un objet {...}"]

    # On cherche tous les champs obligatoires manquants ou vides (id, nom, ip, environnement, services).
    manquants = [champ for champ in CHAMPS_OBLIGATOIRES if _est_vide(enreg.get(champ))]
    # S'il en manque, on s'arrête là pour cette machine : une erreur par champ manquant.
    if manquants:
        return None, [f"champ manquant : {champ}" for champ in manquants]

    # À partir d'ici on accumule les erreurs pour toutes les signaler d'un coup.
    erreurs = []
    ip = str(enreg["ip"]).strip()  # on récupère l'IP en texte, sans espaces autour
    if not ip_valide(ip):  # vérifie le format IPv4 : 4 nombres de 0 à 255 séparés par des points
        erreurs.append(f"adresse IPv4 invalide : {ip}")

    # On met l'environnement en minuscules pour accepter "Production" ou "TEST".
    environnement = str(enreg["environnement"]).strip().lower()
    if environnement not in ENVIRONNEMENTS:  # seulement "production" ou "test" sont autorisés
        erreurs.append(f"environnement inconnu : {enreg['environnement']} (attendu : production ou test)")

    # On vérifie la liste des services ; leurs erreurs s'ajoutent à celles de la machine.
    services, erreurs_services = valider_services(enreg["services"])
    erreurs.extend(erreurs_services)  # extend ajoute tous les messages d'un coup

    # Une seule erreur suffit pour rejeter la machine (on ne garde pas une machine à moitié juste).
    if erreurs:
        return None, erreurs
    # Machine correcte : on renvoie une version nettoyée, avec des valeurs au bon format.
    return {
        "id": str(enreg["id"]).strip(),  # identifiant sans espaces
        "nom": str(enreg["nom"]).strip(),  # nom sans espaces
        "ip": ip,  # IP déjà vérifiée
        "environnement": environnement,  # en minuscules
        "services": services,  # seulement les services propres
    }, []  # liste d'erreurs vide = tout va bien


def valider_inventaire(enregistrements):
    """Vérifie toutes les machines.

    - Une machine invalide est ignorée et notée dans les anomalies.
    - Si un identifiant apparaît deux fois, la 2e machine est rejetée.
    Renvoie (machines_valides, anomalies).
    """
    machines, anomalies = [], []  # les machines gardées et les problèmes rencontrés
    # Un set retient les identifiants déjà acceptés ; la recherche dedans est très rapide.
    ids_deja_vus = set()

    # On traite les machines une par une ; numero sert à dire "l'enregistrement n°3 est faux".
    for numero, enreg in enumerate(enregistrements, start=1):
        machine, erreurs = valider_machine(enreg)  # vérification complète de cette machine
        # Machine valide mais id déjà pris : c'est un doublon, on rejette cette 2e machine.
        if machine is not None and machine["id"] in ids_deja_vus:
            machine, erreurs = None, [f"identifiant dupliqué : {enreg['id']}"]

        # Machine rejetée : on note l'anomalie mais on CONTINUE la boucle (pas de plantage),
        # pour qu'une seule ligne fausse n'empêche pas de superviser toutes les autres machines.
        if machine is None:
            # On récupère l'id si possible pour aider à retrouver la machine fautive, sinon "?".
            identifiant = enreg.get("id", "?") if isinstance(enreg, dict) else "?"
            anomalies.append({
                "source": "inventaire",  # d'où vient le problème
                "enregistrement": numero,  # position dans le fichier
                "id": str(identifiant),  # identifiant de la machine (ou "?")
                "erreurs": erreurs,  # la liste des raisons du rejet
            })
        else:  # machine acceptée
            ids_deja_vus.add(machine["id"])  # on retient son id pour détecter les doublons suivants
            machines.append(machine)  # on l'ajoute aux machines valides

    return machines, anomalies  # le programme principal affichera les deux


# ---------------------------------------------------------------------------
# Filtrage
# ---------------------------------------------------------------------------

def filtrer_par_environnement(machines, environnement=None):
    """Renvoie les machines d'un environnement (production / test).

    Si environnement est vide ou None, renvoie toutes les machines.
    """
    if not environnement:  # aucun filtre demandé
        return list(machines)  # on renvoie une copie de la liste complète
    environnement = environnement.strip().lower()  # on normalise comme dans valider_machine
    # Liste en compréhension : on garde seulement les machines du bon environnement.
    return [m for m in machines if m["environnement"] == environnement]
