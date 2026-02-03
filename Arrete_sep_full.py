#will be used to seperate the vu and the Articles and everything instead of having it all in one paragraph. technicaly this will be the one used to make the json's that wil be stored in the Database.
import argparse
import os
import re
import json

def extract_numero_raa(text):
    m2 = re.search(r'\bN[°ºo]?\s*(\d{2}-\d{4}-\d{3})', text, flags=re.IGNORECASE)
    if m2:
        return m2.group(1)
    return None

def extract_publication_date(text):
    patterns = [
        r'PUBLI[ÉE] LE\s+(\d{1,2} [A-ZÉÈÊËÎÂÔÛÙÜÇ\-]{3,20} \d{4})',
        r'(\d{1,2} [A-ZÉÈÊËÎÂÔÛÙÜÇ\-]{3,20} \d{4})\s*[-–—]\s*N[°ºo]?\s*\d{2}-\d{4}-\d{3}',
        r'Recueil.{0,20}(\d{1,2} [A-ZÉÈÊËÎÂÔÛÙÜÇ\-]{3,20} \d{4})'
    ]
    for pat in patterns:
        match = re.search(pat, text, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip().upper()
    return None

def extract_prefecture_from_numero_raa(raa):
    if raa:
        match = re.match(r"(\d{2})-", raa)
        if match:
            return match.group(1)
    return None

def split_arrete_blocks(text):
    pattern = re.compile(
        r'(?im)^[ \t]*(ARR[ÊE]T[ÉE]|ARRÊTÉ PRÉFECTORAL)\s+n[°ºo]',
        flags=re.MULTILINE
    )
    indices = [m.start() for m in pattern.finditer(text)]
    if not indices:
        return []
    indices.append(len(text))
    blocks = []
    for i in range(len(indices) - 1):
        blocks.append(text[indices[i]:indices[i+1]].strip())
    return blocks

def parse_arrete_block(block):
    lines = block.strip().splitlines()
    vu, sur, considerant, articles, annexes, signataire = [], [], [], [], None, None
    warnings = []
    article_buffer = []

    titre_lines = []
    found_titre_start = False
    for line in lines:
        l = line.strip()
        if not found_titre_start:
            if re.search(r"arr[êe]t[ée]( préfectoral)? n[°ºo]", l, flags=re.IGNORECASE):
                found_titre_start = True
                titre_lines.append(l)
        elif found_titre_start:
            if l == "" or re.match(r"^\s*(VU|SUR|CONSID[ÉE]RANT|ARTICLE|ARRÊT[ÉE]|FAIT À|LA PR[ÉE]F|LE PR[ÉE]F)", l, flags=re.IGNORECASE):
                break
            titre_lines.append(l)
    titre = " ".join(titre_lines).strip() or None
    if titre and len(titre) > 250:
        warnings.append("Titre potentiellement tronqué (très long titre)")

    state = None
    for line in lines:
        l = line.strip()
        l_upper = l.upper()
        if re.match(r'^\s*VU\b', l_upper):
            state = "vu"
            vu.append(l)
        elif re.match(r'^\s*SUR\b', l_upper):
            state = "sur"
            sur.append(l)
        elif re.match(r'^\s*CONSID[ÉE]RANT\b', l_upper):
            state = "considérant"
            considerant.append(l)
        elif re.match(r'^\s*ARTICLE\b', l_upper) or l_upper == "ARRÊTE":
            state = "articles"
            if l_upper != "ARRÊTE":
                article_buffer.append(l)
        elif re.match(r'^\s*FAIT À|^SIGN[ÉE]|^POUR LE PR[ÉE]F|^LA PR[ÉE]F', l_upper):
            state = "signataire"
            if signataire is None:
                signataire = l
            else:
                signataire += " " + l
        elif l_upper.startswith("ANNEXE"):
            state = "annexes"
            if annexes is None:
                annexes = l
            else:
                annexes += "\n" + l
        else:
            if state == "vu":
                vu.append(l)
            elif state == "sur":
                sur.append(l)
            elif state == "considérant":
                considerant.append(l)
            elif state == "articles":
                article_buffer.append(l)
            elif state == "signataire":
                signataire += " " + l
            elif state == "annexes":
                annexes += "\n" + l
    if article_buffer:
        articles = [" ".join(article_buffer)]

    return {
        "titre": titre,
        "vu": "\n".join(vu) if vu else None,
        "sur": "\n".join(sur) if sur else None,
        "considérant": "\n".join(considerant) if considerant else None,
        "articles": articles if articles else None,
        "signataire": signataire or None,
        "annexes": annexes or None,
        "warnings": warnings if warnings else None
    }

def process_file(file_path, output_dir):
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    numero_raa = extract_numero_raa(content)
    date_publication = extract_publication_date(content)
    prefecture = extract_prefecture_from_numero_raa(numero_raa)

    blocks = split_arrete_blocks(content)
    for i, block in enumerate(blocks):
        parsed = parse_arrete_block(block)
        parsed["numero_raa"] = numero_raa
        parsed["date_publication"] = date_publication
        parsed["prefecture"] = prefecture

        suffix = f"-{i+1:02d}" if len(blocks) > 1 else "-01"
        base = numero_raa if numero_raa else os.path.splitext(os.path.basename(file_path))[0]
        outname = f"{base}{suffix}.json"

        os.makedirs(output_dir, exist_ok=True)
        outpath = os.path.join(output_dir, outname)
        with open(outpath, "w", encoding="utf-8") as jf:
            json.dump(parsed, jf, ensure_ascii=False, indent=2)
        print(f"Sauvegardé : {outpath}")

def process_pref_mode(pref, base_output):
    folder = os.path.join("data", pref, "raa")
    if not os.path.isdir(folder):
        print("Dossier introuvable :", folder)
        return
    for file in sorted(os.listdir(folder)):
        if file.lower().endswith(".txt"):
            process_file(os.path.join(folder, file), base_output)

def process_whole_mode(data_root, base_output):
    if not os.path.isdir(data_root):
        print("Répertoire introuvable :", data_root)
        return
    for pref in sorted(os.listdir(data_root)):
        pref_path = os.path.join(data_root, pref, "raa")
        if not os.path.isdir(pref_path):
            continue
        for file in sorted(os.listdir(pref_path)):
            if file.lower().endswith(".txt"):
                process_file(os.path.join(pref_path, file), base_output)

def main(args):
    mode = args.mode
    output_dir = args.output if args.output else "output"

    if mode == "pref":
        process_pref_mode("pref"+args.prefecture, output_dir)
    elif mode == "whole":
        process_whole_mode(args.data_dir, output_dir)
    else:
        print("Mode inconnu. Choisir entre : pref, whole.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Arrete_sep with multiple input modes: 'pref' or 'whole'."
    )
    parser.add_argument(
        "--mode",
        required=True,
        choices=["pref", "whole"],
        help="'pref' pour traiter une préfecture (data/<pref>/raa),  'whole' pour toutes les préfectures dans data."
    )
    parser.add_argument(
        "--prefecture",
        help="Code de la préfecture (ex : 01) si mode='pref'."
    )
    parser.add_argument(
        "--data_dir",
        default="data",
        help="Répertoire racine contenant toutes les préfectures si mode='whole'. (Par défaut : data)"
    )
    parser.add_argument(
        "--output",
        required=False,
        help="Dossier de sortie où seront créés les JSON (pas de sous‐répertoires date pour la version full)."
    )
    args = parser.parse_args()
    main(args)
