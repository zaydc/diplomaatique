import argparse
import os
import re
import json

def extract_prefecture_info(text):
    lines = text.splitlines()
    recueil_idx = None
    for i, line in enumerate(lines[:10]):  # généralement assez tôt dans le fichier
        if re.search(r"RECUEIL\s+DES\s+ACTES", line, re.IGNORECASE):
            recueil_idx = i
            break

    pref_lines = []
    for i, line in enumerate(lines):
        if recueil_idx is not None and i >= recueil_idx:
            break
        txt = line.strip()
        if not txt:
            continue
        if re.search(r"PDF\s+source", txt, re.IGNORECASE):
            continue
        if re.search(r"PUBLI[ÉE]\s+LE", txt, re.IGNORECASE):
            continue
        if re.search(r"RECUEIL\s+DES\s+ACTES", txt, re.IGNORECASE):
            break
        pref_lines.append(txt)

    pref_nom = " ".join(pref_lines).strip()

    return "", pref_nom


def extract_numero_raa(text, source=None):
    m = re.search(r"N[°º]\s*([0-9A-Z]{1,2}-\d{4}-\d{3})", text)
    if m:
        return m.group(1)

    if source:
        m2 = re.search(r"(\d{1,2}-\d{4}-\d{3})", source)
        if m2:
            return m2.group(1)

    return "Inconnu"


def extract_pdf_source(text):
    """
    Extrait la ligne contenant "PDF source" si présente, pour identifier la source.
    """
    for line in text.splitlines():
        if "pdf source" in line.lower():
            return line.split("source", 1)[-1].strip().strip("[]")
    return ""


def extract_publication_date(text):
    """
    Tente d'extraire la date de publication au format "DD MMMM YYYY", e.g. "7 AVRIL 2025".
    """
    patterns = [
        r"publi[eé] le\s+(\d{1,2} [A-ZÉÈËÎÂÔÛÙÜÇ]{3,20} \d{4})",
        r"(\d{1,2} [A-ZÉÈËÎÂÔÛÙÜÇ]{3,20} \d{4})\s*[-–—]\s*n[°º]?\s*\d{2}-\d{4}-\d{3}",
        r"recueil.{0,20}(\d{1,2} [A-ZÉÈËÎÂÔÛÙÜÇ]{3,20} \d{4})",
    ]
    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            return m.group(1).strip().upper()
    return "Inconnue"


def clean_title_block(block_lines):
    """
    Concatène les lignes du bloc titre jusqu'à trouver un marqueur de fin (VU, SUR, CONSIDÉRANT…).
    Retourne la chaîne nettoyée.
    """
    title_lines = []
    for line in block_lines:
        if re.search(r"^\s*(VU|SUR|CONSIDÉRANT)", line.upper()):
            break
        title_lines.append(line.strip())
    return " ".join(title_lines).strip()


def normalize_title(titre):
    """
    Met en minuscules, réduit espaces, supprime caractères non alphanumériques.
    """
    titre = titre.lower()
    titre = re.sub(r"\s+", " ", titre)
    titre = re.sub(r"[^\w\s]", "", titre)
    return titre.strip()


def deduplicate_titles_strict(titles):
    normalized_map = {}
    for titre in titles:
        key = normalize_title(titre)
        normalized_map[key] = titre

    keys = list(normalized_map.keys())
    to_remove = set()
    for i, k1 in enumerate(keys):
        for j, k2 in enumerate(keys):
            if i != j and k2.startswith(k1) and len(k1) < len(k2):
                to_remove.add(k2)

    return [v for k, v in normalized_map.items() if k not in to_remove]




#Pour le moment il faut encore du travailer. - Need to work on the order , and sometimes it dosn't detect it means the logic isn't good yet.
#A way i can do something would be to put the first 2 methodes first and then delete the text that was extracted so that we can take the rest?
#Another way is take the Titles taken from the previous methodes and search for them to take the whole text?
def method1_extract(text):
    """
    Méthode 1 
    ignorant :
      • Le sommaire
      • Les pages de titre (_Pref_)
      • Les pieds-de-page répétitifs

    Pour chaque bloc arrêté détecté (ligne contenant "ARRÊTÉ" ou "AP n°"), on :
      1) Repère le début à cette ligne.
      2) Cherche la fin au marqueur de signature ou annexe.
      3) Extrait le titre (jusqu'au premier mot-clé Vu/Sur/Considérant/Article).
      4) Construit le corps du texte (à partir de ce mot-clé).
      5) Indique si une annexe est présente.

    Retourne une liste de dicts, dans l'ordre d'apparition :
      { "titre": str, 
        "texte": str, 
        "annexe": bool 
        }
    """
    lines = text.splitlines()
    n = len(lines)
    mask = [False] * n

    for i, line in enumerate(lines):
        if re.search(r"\bSommaire\b", line, re.IGNORECASE):
            j = i
            while j < n and not re.match(r"^\s*\d+\s*$", lines[j].strip()):
                mask[j] = True
                j += 1
            if j < n:
                mask[j] = True
            for k in range(i, j + 1):
                mask[k] = True
            break

    i = 0
    while i < n:
        if "_Pref_" in lines[i]:
            j = i
            while j < n and not re.match(r"^\s*\d+\s*$", lines[j].strip()):
                mask[j] = True
                j += 1
            if j < n:
                mask[j] = True
            for k in range(i, j + 1):
                mask[k] = True
            i = j + 1
        else:
            i += 1

    footer_re = re.compile(r".+ - [0-9A-Z]{1,2}-\d{4}-\d{2}-\d{2}-\d{5} - .+")
    for idx, line in enumerate(lines):
        if footer_re.match(line):
            mask[idx] = True

    filtered = [lines[idx] for idx in range(n) if not mask[idx]]

    start_re = re.compile(r"\b(?:ARR[EÉ]T[ÉE]|AP n°)\b", re.IGNORECASE)
    end_re = re.compile(r"^(?:Fait à|Signé|SIGNE|Annexe)\b", re.IGNORECASE)
    stop_title_re = re.compile(r"^(?:Vu\b|Sur\b|Considérant|Article)\b", re.IGNORECASE)

    results = []
    idx = 0
    length = len(filtered)

    while idx < length:
        if start_re.search(filtered[idx]):
            start_idx = idx
            j = idx + 1
            while j < length and not end_re.match(filtered[j]):
                j += 1
            end_idx = j + 1 if j < length else length

            block = filtered[start_idx:end_idx]

            title_lines = []
            for line in block:
                if stop_title_re.match(line):
                    break
                title_lines.append(line.strip())
            titre = re.sub(r"\s+", " ", " ".join(title_lines)).strip()

            body_start = 0
            for pos, line in enumerate(block):
                if stop_title_re.match(line):
                    body_start = pos
                    break
            texte = "\n".join(block[body_start:]).strip()

            annexe_flag = any(l.strip().lower().startswith("annexe") for l in block)

            results.append({
                "titre": titre,
                "texte": texte,
                "annexe": annexe_flag
            })

            idx = end_idx
        else:
            idx += 1

    return results



def method2_extract(text):
    """
    Méthode 2 ("Sommaire") :

    1) On cherche la première occurrence (insensible à la casse) de "Sommaire".
       S'il n'y en a pas, on renvoie [].

    2) À partir de cette ligne, on collecte toutes les lignes qui suivent,
       jusqu'à (et incluant) la première ligne qui ne contient
       qu'un chiffre (ex : "2" ou "15"). Cette zone est le bloc « Sommaire ».

    3) On reconstitue ce bloc en une seule chaîne summary_text (avec des "\n").

    4) On applique un regex en mode DOTALL pour repérer TOUTES les occurrences de :
         (n° d'arrêté) + (texte du titre…) + ( X pages ) Page Y

    6) On retourne une liste de dictionnaires :
         [
           { "numero": "01-2025-04-02-00008", 
             "titre":   "ARRÊTÉ PRÉFECTORAL portant autorisation d'acquisition, de détention et de conservation d'armes de catégories D pour la commune de Neyron" },
           { "numero": "01-2025-04-01-00007", 
             "titre":   "Arrêté portant modification de l'arrêté préfectoral du 10 janvier 2025 portant délimitation des zones d'éligibilité ..." },
           ...
         ]
    """

    lines = text.splitlines()
    n = len(lines)

    start_idx = -1
    for i, line in enumerate(lines):
        if re.search(r"\bSommaire\b", line, re.IGNORECASE):
            start_idx = i + 1
            break
    if start_idx == -1:
        return []

    end_idx = start_idx
    while end_idx < n and not re.match(r"^\s*\d+\s*$", lines[end_idx]):
        end_idx += 1
    if end_idx < n:
        end_idx += 1

    summary_lines = lines[start_idx:end_idx]
    summary_text = "\n".join(summary_lines)

    pattern = re.compile(
        r"(\d{1,2}-\d{4}-\d{2}-\d{2}-\d{5})" 
        r"\s*-\s*"
        r"(.*?)"
        r"\(\s*\d+\s*pages?\s*\)\s*Page\s*\d+",
        re.IGNORECASE | re.DOTALL
    )

    result = []
    for match in pattern.finditer(summary_text):
        numero_arrete = match.group(1).strip()
        titre_brut = match.group(2).strip()

        titre_nettoye = titre_brut.replace("\n", " ")
        titre_nettoye = re.sub(r"\s+", " ", titre_nettoye).strip()
        if titre_nettoye.endswith("."):
            titre_nettoye = titre_nettoye[:-1].strip()

        result.append({
            "numero": numero_arrete,
            "titre": titre_nettoye
        })

    return result


import re

def method3_extract(text):
    """
    Troisième méthode Page de titre :
    • On parcourt tout le texte à la recherche de lignes isolées
      correspondant à un numéro d'arrêté (ex : "01-2025-04-02-00008" ou "2A-2025-04-11-00013").
    • Pour chaque ligne i qui correspond à ce pattern :
        1) On remonte pour trouver la première ligne non vide et non purement numérique au-dessus :
           c'est le header (par ex. "01_Pref_Préfecture de l'Ain" ou "Direction Départementale de ...").
        2) On lit ensuite les lignes sous la ligne i jusqu'à rencontrer :
           - soit une ligne ne comportant que des chiffres (numéro de page du pied de page),
           - soit une ligne qui contient à la fois le header et le numéro (concaténation en bas de page)
        3) On nettoie le titre en supprimant les sauts de ligne, en réduisant les espaces et en supprimant un éventuel point final.
    • On retourne une liste de dictionnaires pour chaque arrêté trouvé :
      [
        { "numero": "01-2025-04-02-00008", 
          "titre":  "ARRÊTÉ PRÉFECTORAL portant autorisation d'acquisition, de détention et de conservation d'armes de catégories D pour la commune de Neyron." },
        { "numero": "..." , "titre": "..." },
        …
      ]
    """

    lines = text.splitlines()
    n = len(lines)
    results = []

    for i, line in enumerate(lines):
        stripped = line.strip()
        if re.match(r"^[0-9A-Z]{1,2}-\d{4}-\d{2}-\d{2}-\d{5}$", stripped):
            numero = stripped

            j = i - 1
            header_line = ""
            while j >= 0:
                s = lines[j].strip()
                if s and not re.match(r"^\d+\s*$", s):
                    header_line = s
                    break
                j -= 1

            title_lines = []
            k = i + 1
            while k < n:
                s = lines[k].strip()

                if not s:
                    k += 1
                    continue

                if re.match(r"^\d+\s*$", s):
                    break

                if header_line and numero and (header_line in s) and (numero in s):
                    break

                title_lines.append(s)
                k += 1

            titre_brut = " ".join(title_lines)
            titre_nettoye = re.sub(r"\s+", " ", titre_brut).strip()
            results.append({
                "numero": numero,
                "titre": titre_nettoye
            })

    return results


"""
methodes to add :
- AP
- Avenant
- Décision
- Délégation
"""


def extract_all_titres(text):
    t1 = method1_extract(text)
    t2 = method2_extract(text)
    t3 = method3_extract(text)

    max_n = max(len(t1), len(t2), len(t3))
    arretes = []

    for i in range(max_n):
        titre1 = t1[i] if i < len(t1) else ""
        if i < len(t2):
            numero2 = t2[i]["numero"]
            titre2  = t2[i]["titre"]
        else:
            numero2 = ""
            titre2  = ""
        titre3 = t3[i] if i < len(t3) else ""

        # Tronquer à 255 caractères si nécessaire
        if len(titre1) > 255:
            titre1 = titre1[:255]
        if len(titre2) > 255:
            titre2 = titre2[:255]
        if len(titre3) > 255:
            titre3 = titre3[:255]

        arretes.append({
            "methode1":        titre1,
            "methode2_numero": numero2,
            "methode2_titre":  titre2,
            "methode3":        titre3
        })

    return arretes


def month_number(month_str):
    mapping = {
        "JANVIER": "01", "FÉVRIER": "02", "FEVRIER": "02",
        "MARS": "03", "AVRIL": "04", "MAI": "05", "JUIN": "06",
        "JUILLET": "07", "AOÛT": "08", "AOUT": "08",
        "SEPTEMBRE": "09", "OCTOBRE": "10", "NOVEMBRE": "11",
        "DÉCEMBRE": "12", "DECEMBRE": "12"
    }
    for key in mapping:
        if key in month_str.upper():
            return mapping[key]
    return "00"


def save_arrete_json(arrete, index, metadata, base_output):
    pref_id   = metadata.get("prefecture_id", "")
    pref_nom  = metadata.get("prefecture_nom", "")
    raa       = metadata.get("numero_raa", "Inconnu")
    source    = metadata.get("source", "")
    date_pub  = metadata.get("date_publication", "")

    uid = f"{pref_id}-{raa}-{index+1:02d}"
    os.makedirs(base_output, exist_ok=True)
    output_path = os.path.join(base_output, f"{uid}.json")

    arrete_data = {
        "uid": uid,
        "prefecture": {
            "id": pref_id,
            "nom": pref_nom
        },
        "numero_raa": raa,
        "source": source,
        "date_publication": date_pub,
        "titre": {
            "methode1":        arrete.get("methode1", ""),
            "methode2_numero": arrete.get("methode2_numero", ""),
            "methode2_titre":  arrete.get("methode2_titre", ""),
            "methode3":        arrete.get("methode3", "")
        },
        "fichier": metadata.get("fichier", "")
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(arrete_data, f, ensure_ascii=False, indent=2)

    print(f"→ {output_path}")


def process_pref_mode(pref, base_output):
    """
    Traite les fichiers d'une préfecture donnée (data/<pref>/raa/*.txt).
    """
    dossier = os.path.join("data", pref, "raa")
    if not os.path.isdir(dossier):
        print("Dossier introuvable :", dossier)
        return
    for file in sorted(os.listdir(dossier)):
        if file.lower().endswith(".txt"):
            process_file(os.path.join(dossier, file), base_output)


def process_whole_mode(data_root, base_output):
    """
    Parcourt toutes les préfectures dans data_root et traite leurs .txt.
    """
    if not os.path.isdir(data_root):
        print("Répertoire introuvable :", data_root)
        return
    for pref in sorted(os.listdir(data_root)):
        chemin_pref = os.path.join(data_root, pref, "raa")
        if not os.path.isdir(chemin_pref):
            continue
        for file in sorted(os.listdir(chemin_pref)):
            if file.lower().endswith(".txt"):
                process_file(os.path.join(chemin_pref, file), base_output)


def process_file(filepath, base_output):
    with open(filepath, "r", encoding="utf-8") as f:
        text = f.read()

    pref_id, pref_nom = extract_prefecture_info(text)

    numero_raa = extract_numero_raa(text)

    if numero_raa and numero_raa != "Inconnu":
        parts = numero_raa.split("-", 1)
        if parts:
            pref_id = parts[0]

    source   = extract_pdf_source(text)
    date_pub = extract_publication_date(text)
    arretes = extract_all_titres(text)

    metadata = {
        "prefecture_id":    pref_id,
        "prefecture_nom":   pref_nom,
        "numero_raa":       numero_raa,
        "source":           source,
        "date_publication": date_pub,
        "fichier":          os.path.basename(filepath)
    }

    for idx, ar in enumerate(arretes):
        save_arrete_json(ar, idx, metadata, base_output)

def main_lite(args):
    mode = args.mode
    output_dir = args.output if args.output else "output"

    if mode == "pref":
        if not args.prefecture:
            print("Le paramètre --prefecture est requis pour le mode 'pref'.")
            return
        process_pref_mode("pref"+args.prefecture, base_output)
    elif mode == "whole":
        process_whole_mode(args.data_dir, base_output)
    else:
        print("Mode inconnu. Choisir entre : pref, whole.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Arrete_seprate complet avec extraction de préfecture et RAA."
    )
    parser.add_argument(
        "--mode",
        required=True,
        choices=["pref", "whole"],
        help=(
            "'pref' pour traiter data/<pref>/raa/*.txt, "
            "'whole' pour toutes les préfectures dans data."
        )
    )
    parser.add_argument(
        "--prefecture",
        help="Code de la préfecture (ex: 01) si mode='pref'."
    )
    parser.add_argument(
        "--data_dir",
        help="Répertoire racine contenant toutes les préfectures si mode='whole' (défaut 'data').",
        default="data"
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Dossier de sortie où seront créés les JSON (ex: output)."
    )
    args = parser.parse_args()
    main_lite(args)
