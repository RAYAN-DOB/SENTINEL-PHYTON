"""
interface.py — Interface graphique simple d'ASSR Sentinel (extension facultative).

Lancement :
    python interface.py

L'interface NE remplace PAS le menu en console (main.py reste obligatoire).
Elle réutilise exactement les mêmes fonctions que main.py : on clique sur un
bouton au lieu de taper un numéro, et le texte affiché est le même.
"""

# COMMENT LIRE CE FICHIER :
# 1) On crée une fenêtre tkinter (bibliothèque graphique fournie avec Python, rien à installer).
# 2) Chaque bouton appelle une fonction "action_..." déjà écrite dans main.py.
# 3) Ce que ces fonctions affichent avec print() est récupéré et recopié dans la zone de texte.
# 4) En haut, un petit tableau de bord résume le résultat avec 4 chiffres en couleur.

import io                                    # io.StringIO : une "fausse console" qui garde le texte en mémoire
import tkinter as tk                         # tkinter : la bibliothèque standard pour faire des fenêtres
from contextlib import redirect_stdout       # redirect_stdout : envoie les print() dans notre fausse console
from tkinter import messagebox, ttk          # messagebox : fenêtres d'erreur ; ttk : boutons plus modernes

import main                                  # on réutilise les actions du menu écrites dans main.py
from src import incidents                    # module des incidents (changer de statut, lister...)
from src.outils import ErreurDonnees, ErreurMetier  # nos deux types d'erreurs, pour les afficher proprement


class FenetreSentinel:
    """La fenêtre principale : tableau de bord, boutons et zone de résultats."""

    def __init__(self, racine):
        # On garde la fenêtre tkinter pour pouvoir y ajouter des éléments.
        self.racine = racine
        racine.title("ASSR Sentinel")                      # titre affiché en haut de la fenêtre
        racine.geometry("1100x650")                        # taille de départ : 1100 pixels sur 650

        # On prépare l'état exactement comme main.py : arguments par défaut + config.json.
        arguments = main.lire_arguments([])                # [] = aucune option, donc config.json par défaut
        self.etat = main.preparer_etat(arguments)          # charge la config et les incidents sauvegardés
        main.configurer_journalisation(self.etat["config"]["fichiers"]["dossier_sortie"])  # out/sentinel.log

        self.creer_tableau_de_bord()                       # les 4 chiffres en haut
        self.creer_boutons()                               # la colonne de boutons à gauche
        self.creer_zone_texte()                            # la grande zone de résultats à droite
        self.ecrire("Bienvenue ! Cliquez sur « Tout lancer » pour une démonstration complète.\n")

    # ------------------------------------------------------------------ construction de la fenêtre

    def creer_tableau_de_bord(self):
        """4 cases en haut : services UP, services en panne, alertes, incidents ouverts."""
        cadre = tk.Frame(self.racine, pady=8)              # un cadre = une boîte qui regroupe des éléments
        cadre.pack(fill="x")                               # le cadre prend toute la largeur
        self.chiffres = {}                                 # dictionnaire nom -> étiquette, pour les mettre à jour
        cases = [("Services UP", "#2e7d32"),               # vert
                 ("Services en panne", "#c62828"),         # rouge
                 ("Alertes", "#ef6c00"),                   # orange
                 ("Incidents ouverts", "#1565c0")]         # bleu
        for nom, couleur in cases:                         # on crée une case pour chaque indicateur
            case = tk.Frame(cadre, bd=1, relief="solid", padx=20, pady=6)  # bordure fine autour de la case
            case.pack(side="left", expand=True, fill="x", padx=6)          # les cases se rangent côte à côte
            chiffre = tk.Label(case, text="–", font=("Segoe UI", 22, "bold"), fg=couleur)  # le gros chiffre
            chiffre.pack()                                 # on l'affiche dans la case
            tk.Label(case, text=nom).pack()                # le texte sous le chiffre
            self.chiffres[nom] = chiffre                   # on le garde pour le changer plus tard

    def creer_boutons(self):
        """La colonne de gauche : un bouton par entrée du menu, le seuil R1 et les incidents."""
        cadre = tk.Frame(self.racine, padx=8)              # boîte qui contiendra tous les boutons
        cadre.pack(side="left", fill="y")                  # collée à gauche, sur toute la hauteur

        # Les mêmes actions que le menu de main.py, dans le même ordre.
        actions = [("▶ Tout lancer (démo)", main.mode_auto),
                   ("1. Charger l'inventaire", lambda etat: main.action_inventaire(etat, interactif=False)),
                   ("2. Supervision simulée", main.action_supervision),
                   ("3. Analyser les journaux SSH", main.action_logs),
                   ("5. Exporter les rapports", main.action_export),
                   ("6. Afficher le résumé", main.action_resume)]
        for texte, fonction in actions:                    # on crée un bouton pour chaque action
            # lambda f=fonction : on "fige" la fonction de ce tour de boucle pour ce bouton précis.
            ttk.Button(cadre, text=texte, width=32,
                       command=lambda f=fonction: self.lancer(f)).pack(pady=3)

        # --- Changement de seuil R1 sans toucher au code ni au fichier config.json ---
        ttk.Separator(cadre).pack(fill="x", pady=8)         # un trait pour séparer les parties
        tk.Label(cadre, text="Seuil R1 (échecs / minutes)").pack()
        ligne = tk.Frame(cadre)                            # petite ligne avec les deux champs côte à côte
        ligne.pack()
        r1 = self.etat["config"]["regles"]["R1"]           # les valeurs actuelles lues dans config.json
        self.nb_echecs = tk.IntVar(value=r1["nb_echecs"])            # variable liée au premier champ
        self.fenetre = tk.IntVar(value=r1["fenetre_minutes"])        # variable liée au deuxième champ
        tk.Spinbox(ligne, from_=1, to=50, width=5, textvariable=self.nb_echecs).pack(side="left")
        tk.Label(ligne, text=" en ").pack(side="left")
        tk.Spinbox(ligne, from_=1, to=120, width=5, textvariable=self.fenetre).pack(side="left")
        tk.Label(ligne, text=" min").pack(side="left")
        ttk.Button(cadre, text="Appliquer et réanalyser", width=32,
                   command=self.appliquer_seuil).pack(pady=3)

        # --- Gestion des incidents ---
        ttk.Separator(cadre).pack(fill="x", pady=8)
        ttk.Button(cadre, text="Convertir les alertes en incidents", width=32,
                   command=self.convertir_alertes).pack(pady=3)
        tk.Label(cadre, text="Incident (ex : INC-0001)").pack()
        self.id_incident = ttk.Entry(cadre, width=20)      # champ où l'on tape l'identifiant
        self.id_incident.pack()
        self.statut = ttk.Combobox(cadre, values=["IN_PROGRESS", "RESOLVED"], width=17, state="readonly")
        self.statut.current(0)                             # IN_PROGRESS sélectionné par défaut
        self.statut.pack(pady=3)
        ttk.Button(cadre, text="Changer le statut", width=32, command=self.changer_statut).pack(pady=3)
        ttk.Button(cadre, text="Lister les incidents", width=32, command=self.lister_incidents).pack(pady=3)

    def creer_zone_texte(self):
        """La grande zone à droite où s'affichent les résultats, avec une barre de défilement."""
        cadre = tk.Frame(self.racine)
        cadre.pack(side="right", fill="both", expand=True, padx=8, pady=8)
        barre = ttk.Scrollbar(cadre)                       # barre de défilement verticale
        barre.pack(side="right", fill="y")
        self.texte = tk.Text(cadre, wrap="word", font=("Consolas", 10), yscrollcommand=barre.set)
        self.texte.pack(fill="both", expand=True)
        barre.config(command=self.texte.yview)             # la barre fait défiler la zone de texte

    # ------------------------------------------------------------------ fonctions utilitaires

    def ecrire(self, texte):
        """Ajoute du texte à la fin de la zone de résultats et descend tout en bas."""
        self.texte.insert("end", texte)
        self.texte.see("end")

    def lancer(self, fonction):
        """Exécute une action de main.py et recopie ce qu'elle affiche dans la fenêtre."""
        console = io.StringIO()                            # fausse console en mémoire
        try:
            with redirect_stdout(console):                 # pendant ce bloc, print() écrit dans "console"
                fonction(self.etat)                        # on lance l'action, comme dans le menu
        except (ErreurDonnees, ErreurMetier) as erreur:    # fichier manquant, incident inconnu, etc.
            messagebox.showerror("Erreur", str(erreur))    # message clair au lieu d'un plantage
        self.ecrire(console.getvalue() + "\n")             # on affiche tout ce qui a été "imprimé"
        self.mettre_a_jour_tableau()                       # et on rafraîchit les 4 chiffres

    def mettre_a_jour_tableau(self):
        """Recalcule les 4 chiffres du tableau de bord à partir de l'état."""
        supervision = self.etat["supervision"]             # None tant que la supervision n'a pas été lancée
        if supervision:
            g = supervision["global"]                      # bilan global : UP, DOWN, ERROR, total
            self.chiffres["Services UP"].config(text=f"{g['UP']}/{g['total']}")
            self.chiffres["Services en panne"].config(text=str(g["DOWN"] + g["ERROR"]))
        base = self.etat["base"]                           # la base des alertes et des incidents
        self.chiffres["Alertes"].config(text=str(len(base["alertes"])))
        ouverts = [i for i in incidents.lister_incidents(base) if i["statut"] != "RESOLVED"]
        self.chiffres["Incidents ouverts"].config(text=str(len(ouverts)))

    # ------------------------------------------------------------------ actions des boutons

    def appliquer_seuil(self):
        """Change le seuil R1 en mémoire (pas dans le fichier), puis relance l'analyse des journaux."""
        r1 = self.etat["config"]["regles"]["R1"]
        r1["nb_echecs"] = self.nb_echecs.get()             # nouvelle valeur lue dans le premier champ
        r1["fenetre_minutes"] = self.fenetre.get()         # nouvelle valeur lue dans le deuxième champ
        self.ecrire(f"\n>>> Nouveau seuil R1 : {r1['nb_echecs']} échecs en {r1['fenetre_minutes']} min\n")
        self.lancer(main.action_logs)                      # même analyse, avec le nouveau seuil

    def convertir_alertes(self):
        """Crée un incident pour chaque alerte qui n'en a pas encore."""
        crees = incidents.convertir_toutes_les_alertes(self.etat["base"])
        main.sauvegarder(self.etat)                        # sauvegarde dans out/incidents.json
        self.ecrire(f"\n{len(crees)} incident(s) créé(s) : {', '.join(i['id'] for i in crees) or '-'}\n")
        self.mettre_a_jour_tableau()

    def changer_statut(self):
        """Passe l'incident tapé au statut choisi (OPEN → IN_PROGRESS → RESOLVED)."""
        try:
            incident = incidents.changer_statut(self.etat["base"], self.id_incident.get(), self.statut.get())
            main.sauvegarder(self.etat)
            self.ecrire(f"\n{incident['id']} est maintenant {incident['statut']}.\n")
        except ErreurMetier as erreur:                     # incident inconnu ou transition interdite
            messagebox.showwarning("Action refusée", str(erreur))
        self.mettre_a_jour_tableau()

    def lister_incidents(self):
        """Affiche la liste des incidents et leur statut."""
        liste = incidents.lister_incidents(self.etat["base"])
        self.ecrire("\n--- Incidents ---\n")
        for i in liste:                                    # une ligne par incident
            self.ecrire(f"{i['id']} [{i['statut']}] {i['gravite']} {i['regle']} {i['ip']}\n")
        if not liste:
            self.ecrire("Aucun incident. Cliquez d'abord sur « Convertir les alertes en incidents ».\n")


# On ne lance la fenêtre que si on exécute ce fichier directement (python interface.py).
if __name__ == "__main__":
    try:
        fenetre = tk.Tk()                                  # crée la fenêtre principale
        FenetreSentinel(fenetre)                           # remplit la fenêtre avec nos éléments
        fenetre.mainloop()                                 # boucle qui attend les clics jusqu'à la fermeture
    except ErreurDonnees as erreur:                        # par exemple config.json cassé au démarrage
        messagebox.showerror("Erreur au démarrage", str(erreur))
