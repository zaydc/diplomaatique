import json
from pathlib import Path
from pymongo import MongoClient
 
def import_to_mongo():
    print("Connexion à la base locale")
    # On se connecte à MongoDB qui tourne sur notre ordinateur
    client = MongoClient("mongodb://localhost:27017/")
    db = client["diplomaatique"]
    collection = db["arretes"]  # C'est là qu'on va mettre tous les arrêtés
 
    # On cherche le dossier output dans le même dossier que ce script
    out_dir = Path(__file__).resolve().parent / "output"
    if not out_dir.exists():
        print("Erreur : le dossier 'output' n'existe pas.")
        return
 
    nb_ajouts = 0
    print("Je cherche tous les fichiers JSON dans les dossiers...")
 
    # rglob = cherche dans tous les sous-dossiers automatiquement
    for file in out_dir.rglob("*.json"):
        try:
            with open(file, 'r', encoding='utf-8') as f:
                data = json.load(f)  # On transforme le JSON en dictionnaire Python
 
            if "id" in data:
                # replace_one = si le doc existe déjà avec cet id, on l'écrase
                # upsert=True = si il existe pas, on le crée quand même
                collection.replace_one({"id": data["id"]}, data, upsert=True)
                nb_ajouts += 1
            else:
                print(f"Oups : pas d'id dans le fichier {file.name}")
 
        except Exception as e:
            print(f"Problème avec le fichier {file.name} : {e}")
 
    print(f"C'est fini ! {nb_ajouts} documents ajoutés ou changés dans MongoDB.")
 
if __name__ == "__main__":
    import_to_mongo()  # Lance la fonction si on exécute le fichier directement