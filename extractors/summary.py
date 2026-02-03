import re
from typing import List, Dict, Optional

def clean_title(full_text: str, act_number: str, page_match) -> str:
    title = full_text
    start_idx = full_text.find(act_number)
    end_idx = page_match.start()
    if start_idx != -1 and end_idx != -1:
        title = full_text[start_idx + len(act_number):end_idx].strip(" -:\n")
    return title

def extract_summary(text: str) -> List[Dict[str, Optional[str]]]:
    lines = text.splitlines()
    entries = []
    buffer = []
    current_act = None

    act_id_pattern = re.compile(r'\b(\d{1,2}[AB]?|2[AB])-(\d{4}-\d{2}-\d{2}-\d{5})\b')
    page_info_pattern = re.compile(r'\((\d+) pages?\).*?Page (\d+)', re.IGNORECASE)


    i = 0
    while i < len(lines):
        line = lines[i].strip()
        match = act_id_pattern.search(line)

        if match:
            if current_act and buffer:
                full_text = " ".join(buffer).strip()
                page_match = page_info_pattern.search(full_text)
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
                "page_debut": None
            }
            buffer = [line]
        elif current_act:
            buffer.append(line)
        i += 1

    if current_act and buffer:
        full_text = " ".join(buffer).strip()
        page_match = page_info_pattern.search(full_text)
        if page_match:
            current_act["nb_pages"] = int(page_match.group(1))
            current_act["page_debut"] = int(page_match.group(2))
            current_act["titre"] = clean_title(full_text, current_act["numero"], page_match)
            entries.append(current_act)

    return entries
