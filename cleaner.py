import os
import re
import json

# Demande à l'utilisateur de saisir le nom de la préfecture à traiter
PREF_NAME = input("please enter the pref you want : ").strip()

# Extrait le numéro RAA à partir de l'URL ou du texte
def extract_numero_raa(text):
    match_text = re.search(r"N[°ºo] ?(\d{2}-\d{4}-\d{3})", text)
    return match_text.group(1) if match_text else "Inconnu"

# Extrait la date de publication à partir du texte
def extract_publication_date(text):
    motifs = [
        # "PUBLIÉ LE 8 AVRIL 2025"
        # "publié le 12 JUIN 2023"
        # "publie le 1 MAI 2022" OCR mistake without the accent
        r"publi[eé] le\s+(\d{1,2} [A-ZÉÈÊËÎÂÔÛÙÜÇ]{3,20} \d{4})",
        # "8 AVRIL 2025 - n° 01-2025-114"
        # "12 JUIN 2023–nº 02-2023-098"
        # "1 MAI 2022 — n 03-2022-076" with long dash and no ° symbol
        r"(\d{1,2} [A-ZÉÈÊËÎÂÔÛÙÜÇ]{3,20} \d{4})\s*[-–—]\s*n[°º]?\s*\d{2}-\d{4}-\d{3}",
        # "Recueil publié le 8 AVRIL 2025"
        # "Recueil des actes administratifs - 12 JUIN 2023"
        # "Recueil - publié le 1 MAI 2022"
        r"recueil.{0,20}(\d{1,2} [A-ZÉÈÊËÎÂÔÛÙÜÇ]{3,20} \d{4})",
    ]
    for pattern in motifs:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip().upper()
    return "Inconnue"


# Vérifie si un sommaire est présent dans le texte
def detect_sommaire(text):
    return "sommaire" in text.lower()

# extrait le titre d’un bloc de texte d’arrêté
def clean_title_block(block_lines):
    title_lines = []
    for line in block_lines:
        if re.search(r"^\s*(VU|SUR|CONSIDÉRANT)", line.upper()):
            break
        title_lines.append(line.strip())
    return " ".join(title_lines).strip()

# Normalize un titre pour comparaison (suppression des accents, ponctuations, espaces multiples)
def normalize_title(titre):
    titre = titre.lower()
    titre = re.sub(r"\s+", " ", titre)
    titre = re.sub(r"[^\w\s]", "", titre)
    return titre.strip()

# Supprime les doublons exacts ou très similaires dans les titres d’arrêtés
def deduplicate_arretes_strict(arretes):
    normalized_map = {}
    for arrete in arretes:
        key = normalize_title(arrete["titre"])
        normalized_map[key] = arrete

    # Supprimer les titres plus longs qui commencent exactement par des titres plus courts par exaemple :
    '''
    ARRÊTÉ PRÉFECTORAL portant autorisation d'acquisition, de détention et de conservation d'armes de catégories D pour la commune de Neyron. 01_Pref_Préfecture de l'Ain - 01-2025-04-02-00008 - ARRÊTÉ PRÉFECTORAL portant autorisation d'acquisition, de détention et de conservation d'armes de catégories D pour la commune de Neyron. 3 esPREFETEDE L'AINLibertéEgalitéFraternité Bureau des Polices AdministrativesPolices Municipales45 avenue Alsace Lorraine - 01012 Bourg-en-Bresse Cedex04.74.32.30.00© pref-polices-municipales@ain.gouv.fr
    VS
    ARRÊTÉ PRÉFECTORAL portant autorisation d'acquisition, de détention et de conservation d'armes de catégories D pour la commune de Neyron
    '''
    keys = list(normalized_map.keys())
    to_remove = set()

    for i, k1 in enumerate(keys):
        for j, k2 in enumerate(keys):
            if i != j and k2.startswith(k1):
                # Si deux titres sont similaires mais l’un est un préfixe exact de l’autre
                if len(k1) < len(k2):
                    to_remove.add(k2)

    final_arretes = [v for k, v in normalized_map.items() if k not in to_remove]
    return final_arretes


# Extrait les arrêtés préfectoraux du texte
def extract_arretes(text):
    lines = text.splitlines()
    arretes = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if re.match(r"^(ARRÊTÉ|ARRÊTÉ PRÉFECTORAL)", line.upper()) and not re.search(r"ARTICLE\s*1", line.upper()):
            block = [line]
            for j in range(i + 1, min(i + 10, len(lines))):
                l = lines[j].strip()
                if any(kw in l.upper() for kw in ["LA PRÉFÈTE", "LE PRÉFET", "SIGNÉ", "FAIT À", "VU", "ARTICLE"]):
                    break
                block.append(l)
            title = clean_title_block(block)
            if title and not re.search(r"ARTICLE\s+1", title.upper()):
                arretes.append({
                    "titre": title,
                    "source": "texte"
                })
            i = j
        else:
            i += 1
    return deduplicate_arretes_strict(arretes)

# Traite un fichier texte et en extrait les métadonnées et arrêtés
def process_file(filepath, prefecture):
    with open(filepath, "r", encoding="utf-8") as f:
        text = f.read()

    numero_raa = extract_numero_raa(text)
    pub_date = extract_publication_date(text)
    sommaire_present = detect_sommaire(text)
    arretes = extract_arretes(text)

    return {
        "fichier": os.path.basename(filepath),
        "prefecture": prefecture,
        "numero_raa": numero_raa,
        "date_publication": pub_date,
        "sommaire_present": sommaire_present,
        "nombre_arretes": len(arretes),
        "arretes": arretes
    }

# Traite tous les fichiers .txt dans un dossier de préfecture donné
def process_prefecture_folder(pref):
    folder = os.path.join("data", pref, "raa")
    if not os.path.isdir(folder):
        print("Dossier introuvable :", folder)
        return

    all_files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".txt")]
    results = []

    for file in sorted(all_files):
        result = process_file(file, pref)
        results.append(result)

    output_file = f"{pref}_arretes.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"Fichier JSON généré : {output_file}")

#main
process_prefecture_folder(PREF_NAME)
