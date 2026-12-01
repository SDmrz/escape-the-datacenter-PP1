import sqlite3
from dataclasses import dataclass
from pathlib import Path

DOSSIER = Path(__file__).parent
FICHIER_BDD = DOSSIER / "evasion_serveur.db"
SCRIPTS_SQL = ["evasion_serveur.sql", "donnees_salle1.sql"]


# ---------- Modèles (correspondent aux tables SQL) ----------

@dataclass
class Question:
    texte: str
    choix: list[str]
    bonne_reponse: int  # indice (0, 1, 2...) de la bonne réponse dans choix


@dataclass
class Gardien:
    nom: str
    vies: int
    questions: list[Question]


@dataclass
class Salle:
    nom: str
    seuil: int
    questions: list[Question]
    gardien: Gardien


# ---------- Accès à la base ----------

def ouvrir_base() -> sqlite3.Connection:
    """Ouvre la base. Si elle n'est pas initialisée, la crée avec les scripts SQL."""
    existait = FICHIER_BDD.exists() and FICHIER_BDD.stat().st_size > 0
    conn = sqlite3.connect(FICHIER_BDD)
    try:
        conn.execute("PRAGMA foreign_keys = ON")  # à refaire à chaque connexion
        table_existe = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='SALLE'"
        ).fetchone()
        if not table_existe:
            for nom_script in SCRIPTS_SQL:
                conn.executescript((DOSSIER / nom_script).read_text(encoding="utf-8"))
    except Exception:
        conn.close()
        if not existait:
            FICHIER_BDD.unlink(missing_ok=True)
        raise
    return conn


def ids_salles(conn: sqlite3.Connection) -> list[int]:
    lignes = conn.execute("SELECT id_salle FROM SALLE ORDER BY ordre").fetchall()
    return [ligne[0] for ligne in lignes]


def charger_questions(conn: sqlite3.Connection, id_salle: int, du_gardien: bool) -> list[Question]:
    questions = []
    lignes = conn.execute(
        "SELECT id_question, enonce FROM QUESTION "
        "WHERE id_salle = ? AND is_gardien = ? ORDER BY id_question",
        (id_salle, int(du_gardien)),
    ).fetchall()

    for id_question, enonce in lignes:
        reponses = conn.execute(
            "SELECT txt_rep, is_right FROM REPONSE WHERE id_question = ? ORDER BY id_reponse",
            (id_question,),
        ).fetchall()
        choix = [texte for texte, _ in reponses]
        bonne = next((i for i, (_, juste) in enumerate(reponses) if juste == 1), None)
        if bonne is None:
            raise ValueError(f"Aucune bonne réponse définie pour la question {id_question}")
        questions.append(Question(enonce, choix, bonne))
    return questions


def charger_salle(conn: sqlite3.Connection, id_salle: int) -> Salle:
    ligne_salle = conn.execute(
        "SELECT nom, seuil_reussite FROM SALLE WHERE id_salle = ?", (id_salle,)
    ).fetchone()
    if ligne_salle is None:
        raise ValueError(f"Salle introuvable : {id_salle}")
    nom, seuil = ligne_salle

    ligne_gardien = conn.execute(
        "SELECT nom, nb_vie FROM GARDIEN WHERE id_salle = ?", (id_salle,)
    ).fetchone()
    if ligne_gardien is None:
        raise ValueError(f"Gardien introuvable pour la salle : {id_salle}")
    nom_gardien, vies = ligne_gardien

    questions = charger_questions(conn, id_salle, du_gardien=False)
    questions_gardien = charger_questions(conn, id_salle, du_gardien=True)
    return Salle(nom, seuil, questions, Gardien(nom_gardien, vies, questions_gardien))


def obtenir_joueur(conn: sqlite3.Connection, nom: str) -> int:
    """Retrouve le joueur par son nom, ou le crée s'il n'existe pas."""
    ligne = conn.execute("SELECT id_joueur FROM JOUEUR WHERE nom = ?", (nom,)).fetchone()
    if ligne:
        return ligne[0]
    curseur = conn.execute("INSERT INTO JOUEUR (nom) VALUES (?)", (nom,))
    conn.commit()
    return curseur.lastrowid


def creer_partie(conn: sqlite3.Connection, id_joueur: int) -> int:
    curseur = conn.execute(
        "INSERT INTO PARTIE (date_debut, statut, score, id_joueur) "
        "VALUES (datetime('now'), 'en_cours', 0, ?)",
        (id_joueur,),
    )
    conn.commit()
    return curseur.lastrowid


def terminer_partie(conn: sqlite3.Connection, id_partie: int, statut: str, score: int) -> None:
    conn.execute(
        "UPDATE PARTIE SET statut = ?, score = ? WHERE id_partie = ?",
        (statut, score, id_partie),
    )
    conn.commit()


def enregistrer_progression(conn: sqlite3.Connection, id_partie: int, id_salle: int,
                            salle_reussie: bool, gardien_battu: bool) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO Progresser (id_partie, id_salle, salle_reussie, gardien_battu) "
        "VALUES (?, ?, ?, ?)",
        (id_partie, id_salle, int(salle_reussie), int(gardien_battu)),
    )
    conn.commit()


# ---------- Affichages ----------

def afficher_historique(conn: sqlite3.Connection, id_joueur: int) -> None:
    lignes = conn.execute(
        "SELECT date_debut, statut, score FROM PARTIE "
        "WHERE id_joueur = ? ORDER BY id_partie DESC",
        (id_joueur,),
    ).fetchall()

    print("\n--- HISTORIQUE DE VOS PARTIES ---")
    if not lignes:
        print("Aucune partie jouée pour l'instant.")
    for date, statut, score in lignes:
        print(f"{date} | {statut:<8} | {score} points")


def afficher_classement(conn: sqlite3.Connection) -> None:
    lignes = conn.execute(
        "SELECT j.nom, p.score, p.date_debut FROM PARTIE p "
        "JOIN JOUEUR j ON j.id_joueur = p.id_joueur "
        "WHERE p.statut IN ('gagnee', 'perdue') "
        "ORDER BY p.score DESC, p.date_debut ASC LIMIT 5"
    ).fetchall()

    print("\n--- TOP 5 DES MEILLEURS SCORES ---")
    if not lignes:
        print("Aucun score enregistré pour l'instant.")
    for rang, (nom, score, date) in enumerate(lignes, start=1):
        print(f"{rang}. {nom:<15} {score:>4} points  ({date})")


# ---------- Logique du jeu ----------

def lire_choix(maximum: int) -> int:
    """Redemande tant que la saisie n'est pas un nombre entre 1 et maximum."""
    while True:
        saisie = input("> ").strip()
        if saisie.isascii() and saisie.isdigit() and 1 <= int(saisie) <= maximum:
            return int(saisie)
        print(f"Entrez un nombre entre 1 et {maximum}.")


def poser(question: Question, numero: int, total: int) -> bool:
    """Affiche une question, lit la réponse, renvoie True si elle est bonne."""
    print(f"\nQuestion {numero}/{total} : {question.texte}")
    for i, choix in enumerate(question.choix, start=1):
        print(f"  {i}. {choix}")

    reponse = lire_choix(len(question.choix))
    juste = reponse - 1 == question.bonne_reponse
    if juste:
        print("✔ Correct !")
    else:
        print(f"✘ Faux. Bonne réponse : {question.choix[question.bonne_reponse]}")
    return juste


def poser_questions(questions: list[Question]) -> int:
    bonnes = 0
    for i, question in enumerate(questions, start=1):
        if poser(question, i, len(questions)):
            bonnes += 1
    return bonnes


def combat_gardien(gardien: Gardien) -> bool:
    print(f"\n=== GARDIEN : {gardien.nom} ===")
    vies = gardien.vies
    if vies <= 0:
        return False
    for i, question in enumerate(gardien.questions, start=1):
        print(f"Vies : {'♥' * vies}")
        if not poser(question, i, len(gardien.questions)):
            vies -= 1
            if vies <= 0:
                return False
    return True


def nouvelle_partie(conn: sqlite3.Connection, id_joueur: int, nom_joueur: str) -> None:
    salles = ids_salles(conn)
    if not salles:
        print("\nAucune salle disponible dans la base de données.")
        return

    id_partie = creer_partie(conn, id_joueur)
    score = 0

    try:
        for numero, id_salle in enumerate(salles, start=1):
            salle = charger_salle(conn, id_salle)

            print(f"\n=== SALLE {numero} : {salle.nom} ===")
            bonnes = poser_questions(salle.questions)
            score += bonnes * 10

            print(f"\nRésultat : {bonnes}/{len(salle.questions)} (seuil : {salle.seuil})")
            if bonnes < salle.seuil:
                print("La porte reste verrouillée... Fin de partie.")
                enregistrer_progression(conn, id_partie, id_salle, False, False)
                terminer_partie(conn, id_partie, "perdue", score)
                return

            print("La porte s'ouvre ! Mais un gardien IA vous attend...")
            gardien_battu = combat_gardien(salle.gardien)
            enregistrer_progression(conn, id_partie, id_salle, True, gardien_battu)
            if not gardien_battu:
                print(f"Le gardien {salle.gardien.nom} vous a vaincu. Fin de partie.")
                terminer_partie(conn, id_partie, "perdue", score)
                return

            score += 50
            print(f"\nSalle {numero} terminée ! Score : {score} points.")

        terminer_partie(conn, id_partie, "gagnee", score)
        print(f"\nBravo {nom_joueur}, vous vous êtes évadé du serveur ! Score final : {score} points.")
    except (KeyboardInterrupt, EOFError):
        terminer_partie(conn, id_partie, "abandonnee", score)
        raise


def main() -> None:
    conn = ouvrir_base()

    try:
        print("=== ÉVASION DU SERVEUR ===")
        print("Vous êtes enfermé dans le datacenter du campus...\n")

        nom_joueur = input("Quel est votre nom ? ").strip() or "Anonyme"
        id_joueur = obtenir_joueur(conn, nom_joueur)

        while True:
            print(f"\n--- MENU ({nom_joueur}) ---")
            print("1. Nouvelle partie")
            print("2. Historique de mes parties")
            print("3. Classement")
            print("4. Quitter")
            choix = lire_choix(4)

            if choix == 1:
                nouvelle_partie(conn, id_joueur, nom_joueur)
            elif choix == 2:
                afficher_historique(conn, id_joueur)
            elif choix == 3:
                afficher_classement(conn)
            else:
                break

        print("À bientôt !")
    except (KeyboardInterrupt, EOFError):
        print("\nSession interrompue.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()