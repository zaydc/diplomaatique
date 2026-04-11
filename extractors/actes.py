import re
from typing import List

# Extraction des actes individuels à partir du texte complet du RAA
_NUM_RE = re.compile(r"\b(?:\d{1,3}|2[AB])-\d{4}-\d{2}-\d{2}-\d{5}\b")

# Extraction du numéro d'arrêté à partir d'une ligne de texte
def _extract_acte_number_from_line(line: str) -> str | None:

    line_stripped = line.strip()
    num_search = _NUM_RE.search(line_stripped)

    # Si un numéro d'arrêté est trouvé dans la ligne, le retourner
    if num_search:
        return num_search.group()

    return None

# Extraction des actes individuels à partir du texte complet du RAA
def extract_actes(text: str) -> List[str]:

    lines = text.splitlines()

    actes = []

    i = 0
    n = len(lines)

    # Parcours ligne par ligne pour identifier les blocs de texte correspondant à chaque arrêté
    while i < n:

        numero = _extract_acte_number_from_line(lines[i])

        # Si la ligne ne contient pas de numéro d'arrêté, passer à la suivante
        if not numero:
            i += 1
            continue

        start_block = i + 1

        j = start_block

        # Parcours des lignes suivantes jusqu'à trouver un nouveau numéro d'arrêté ou la fin du texte
        while j < n:

            next_numero = _extract_acte_number_from_line(lines[j])

            # Si un nouveau numéro d'arrêté est trouvé et qu'il est différent du numéro actuel, cela signifie que le bloc de texte de l'arrêté actuel est terminé
            if next_numero and next_numero != numero:
                break

            j += 1

        end_block = j

        # Extraction du bloc de texte correspondant à l'arrêté actuel
        acte_text = "\n".join(lines[start_block:end_block])

        actes.append(acte_text)

        i = end_block

    return actes