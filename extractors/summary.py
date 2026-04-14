import re
from typing import List, Dict, Optional


def clean_title(full_text: str, act_number: str, page_match) -> str:
    """
    Isole le titre de l'acte depuis la ligne de sommaire.

    Extrait le texte entre le numéro d'acte et la pagination
    "(4 pages) Page 12" pour obtenir un titre propre.
    """
    title = full_text
    start_idx = full_text.find(act_number)
    end_idx = page_match.start()
    if start_idx != -1 and end_idx != -1:
        title = full_text[start_idx + len(act_number) : end_idx].strip(" -:\n")
    return title


def extract_summary(text: str) -> List[Dict[str, Optional[str]]]:
    """
    Extrait le sommaire du RAA sous forme de liste de dictionnaire

    Chaque entrée contient :
    - numéro complet de l'acte,
    - titre,
    - nombre de pages,
    - page de début dans le recueil.
    """
    lines = text.splitlines()
    entries: List[Dict[str, Optional[str]]] = []
    buffer: List[str] = []
    current_act: Optional[Dict[str, Optional[str]]] = None

    # Identifiant d'acte : "1-2024-05-20-00001" ou "2A-2024-05-20-00001" ou "2B..." 
    act_id_pattern = re.compile(r"\b(\d{1,2}[AB]?|2[AB])-(\d{4}-\d{2}-\d{2}-\d{5})\b")
    # Pagination dans le sommaire : "(4 pages) Page 12"
    page_info_pattern = re.compile(r"\((\d+) pages?\).*?Page (\d+)", re.IGNORECASE)

    # Parcours ligne par ligne pour repérer les actes et details de pagination
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        match = act_id_pattern.search(line)

        if match:
            # Si on était déjà en train de traiter un acte, on finalise son extraction avant de passer au suivant
            if current_act and buffer:
                full_text = " ".join(buffer).strip()
                page_match = page_info_pattern.search(full_text)
                # Si on trouve les infos de pagination, on nettoie le titre et on ajoute l'acte dans la liste
                if page_match:
                    current_act["nb_pages"] = int(page_match.group(1))
                    current_act["page_debut"] = int(page_match.group(2))
                    current_act["titre"] = clean_title(full_text, current_act["numero"], page_match)
                    entries.append(current_act)

            act_number = match.group()
            current_act = {
                "numero": act_number,
                "titre": "",
                "nb_pages": None,
                "page_debut": None,
            }
            buffer = [line]
        elif current_act:
            # Accumulation des lignes appartenant au même bloc de sommaire
            buffer.append(line)
        i += 1

    # finalisation du dernier acte 
    if current_act and buffer:
        full_text = " ".join(buffer).strip()
        page_match = page_info_pattern.search(full_text)
        if page_match:
            current_act["nb_pages"] = int(page_match.group(1))
            current_act["page_debut"] = int(page_match.group(2))
            current_act["titre"] = clean_title(full_text, current_act["numero"], page_match)
            entries.append(current_act)

    return entries
