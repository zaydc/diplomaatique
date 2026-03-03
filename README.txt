Projet diplomaatique – extraction d'actes RAA
============================================

Ce petit projet permet d'extraire automatiquement les arretés contenus dans un RAA
(Recueil des Actes Administratifs) a partir :
- d'un PDF converti en texte (OCR),
- et d'un fichier JSON de metadonnees fourni par ATTRAP.


1. Dependances et environnement
-------------------------------

- **Python 3.x** (de preference une version recente, genre 3.10+).
- Les scripts n'utilisent que la bibliotheque standard (pas de `pip install` special).

J'ai teste sous Windows avec `python` dans un terminal, mais ca doit aussi
tourner sous Linux / Mac tant que Python est installe.


2. Scripts principaux
---------------------

- **diplomaatique.py**  
  C'est le script "principal".  
  Il lit le fichier texte du RAA + les metadonnees, puis :
  - detecte les numeros d'arretes via le sommaire,
  - decoupe le gros texte en blocs par arrete,
  - appelle les fonctions du dossier `extractors` pour remplir les champs (visas, articles, auteur, etc.),
  - genere un fichier JSON par arrete dans un dossier de sortie.

- **extractors/metadata.py**  
  Sert a extraire les metadonnees globales du RAA (numero, date de publication,
  departement/prefecture) a partir du texte et de l'URL source.

- **extractors/summary.py**  
  Parcourt la partie "sommaire" du recueil et reconstruit une liste d'actes avec :
  numero, titre, nombre de pages et page de debut.

- **extractors/title_page.py**  
  Essaie de recuperer des titres d'arretes a partir des pages de titre dans le corps
  du document, pour corriger/completer ce que le sommaire n'a pas bien attrape.

- **extractors/main_page.py**  
  Extrait les details administratifs d'un arrete (type, auteur, services, signataire,
  lieu de signature). On se concentre surtout sur l'entete du texte de l'arrete.

- **extractors/visas_articles.py**  
  S'occupe du contenu juridique :
  - les "Vu..." (visas),
  - la phrase "Sur...",
  - le verbe principal (Arrête, Decide, etc.),
  - les "Considérant...",
  - les articles du dispositif.

Anciennement il y avait aussi d'autres scripts (`arrete_separate.py`, `Arrete_sep_full.py`,
`cleaner.py`) qui font un peu la meme chose mais de facon plus experimentale.
`diplomaatique.py` est une tentative plus propre pour factoriser tout ca autour
du dossier `extractors`.


3. Lancer le script
-------------------

Tous les programmes peuvent etre executes avec Python depuis un terminal.
La plupart acceptent l'option `-h` ou `--help` pour afficher l'aide.

Exemple rapide avec le script principal :

    python diplomaatique.py mon_raa.txt metadata.json --output output

Ou bien pour voir les parametres disponibles :

    python diplomaatique.py -h

Dans l'exemple ci-dessus :
- `mon_raa.txt` est le fichier texte du RAA (obtenu apres OCR du PDF),
- `metadata.json` contient les infos d'ATTRAP (URL du PDF, etc.),
- `--output output` precise le dossier ou seront crees les fichiers JSON
  (si on ne met rien, le dossier par defaut est simplement `output`).


4. Structure des sorties
------------------------

Dans le dossier de sortie, on obtient un JSON par arrete, par exemple :

- `01-2024-01-01-00001-01.json`
- `01-2024-01-01-00001-02.json`
- etc.

Chaque fichier contient un document "aplati" avec :
- les metadonnees du RAA,
- les infos administratives de l'arrete,
- le detail du contenu juridique (visas, considerants, articles...).

L'idee est ensuite de pouvoir charger facilement ces JSON dans une base
ou un index pour faire des recherches plus avancees sur les actes.
