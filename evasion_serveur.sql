CREATE TABLE JOUEUR(
   id_joueur INTEGER PRIMARY KEY AUTOINCREMENT,
   nom VARCHAR(50) NOT NULL
);

CREATE TABLE PARTIE(
   id_partie INTEGER PRIMARY KEY AUTOINCREMENT,
   date_debut DATE NOT NULL,
   statut VARCHAR(50) NOT NULL,
   score INT NOT NULL DEFAULT 0,
   id_joueur INT NOT NULL,
   FOREIGN KEY(id_joueur) REFERENCES JOUEUR(id_joueur)
);

CREATE TABLE SALLE(
   id_salle INTEGER PRIMARY KEY AUTOINCREMENT,
   nom VARCHAR(50) NOT NULL,
   ordre INT NOT NULL,
   seuil_reussite INT NOT NULL
);

CREATE TABLE QUESTION(
   id_question INTEGER PRIMARY KEY AUTOINCREMENT,
   enonce VARCHAR(1000) NOT NULL,
   is_gardien INTEGER NOT NULL,
   id_salle INT NOT NULL,
   FOREIGN KEY(id_salle) REFERENCES SALLE(id_salle)
);

CREATE TABLE REPONSE(
   id_reponse INTEGER PRIMARY KEY AUTOINCREMENT,
   txt_rep VARCHAR(200) NOT NULL,
   is_right INTEGER NOT NULL,
   id_question INT NOT NULL,
   FOREIGN KEY(id_question) REFERENCES QUESTION(id_question)
);

CREATE TABLE GARDIEN(
   id_gardien INTEGER PRIMARY KEY AUTOINCREMENT,
   nom VARCHAR(50) NOT NULL,
   nb_vie INT NOT NULL,
   chrono INT,
   id_salle INT NOT NULL,
   UNIQUE(id_salle),
   FOREIGN KEY(id_salle) REFERENCES SALLE(id_salle)
);

CREATE TABLE Progresser(
   id_partie INT,
   id_salle INT,
   gardien_battu INTEGER NOT NULL DEFAULT 0,
   salle_reussie INTEGER NOT NULL DEFAULT 0,
   PRIMARY KEY(id_partie, id_salle),
   FOREIGN KEY(id_partie) REFERENCES PARTIE(id_partie),
   FOREIGN KEY(id_salle) REFERENCES SALLE(id_salle)
);
