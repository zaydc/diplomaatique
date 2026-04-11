import re
from typing import List, Optional

# Extraction des actes individuels à partir du texte complet du RAA
# Format standard : XX-AAAA-MM-JJ-NNNNN (ex: 08-2025-03-31-00001, 2A-2025-03-21-00005)
_NUM_RE = re.compile(r"\b(?:\d{1,3}|2[AB])-\d{4}-\d{2}-\d{2}-\d{5}\b")

# Formats de numéros d'arrêté non standards (fallback pour pref06, pref68, etc.)
# Activés uniquement si le format standard est absent du RAA et si ≥2 occurrences sont détectées.
_FALLBACK_NUM_RES = [
    # "BDSC-2025-37-01", "BSI-2025-37-02" (pref68)
    re.compile(r"\b([A-Z]{2,6}-\d{4}-\d{1,3}-\d{1,4})\b"),
    # "2025-DREAL-EBP-0031" (pref68)
    re.compile(r"\b(\d{4}-[A-Z]{2,6}-[A-Z]{2,6}-\d{3,5})\b"),
    # "n° 2025-002", "N° 2025-1234" (pref06 et cas généraux)
    re.compile(r"n[°ºo]\s*(\d{4}-\d{2,5})\b", re.IGNORECASE),
]


def _extract_acte_number_from_line(line: str, extra_res: Optional[List[re.Pattern]] = None) -> Optional[str]:
    """Extrait un numéro d'acte depuis une ligne. `extra_res` : regex fallback."""
    line_stripped = line.strip()
    num_search = _NUM_RE.search(line_stripped)
    if num_search:
        return num_search.group()

    if extra_res:
        for rx in extra_res:
            m = rx.search(line_stripped)
            if m:
                return m.group(1) if m.groups() else m.group(0)

    return None


def _select_fallback_regexes(text: str) -> List[re.Pattern]:
    """Sélectionne les regex fallback ayant ≥2 occurrences distinctes dans le texte."""
    selected: List[re.Pattern] = []
    for rx in _FALLBACK_NUM_RES:
        matches = rx.findall(text)
        uniques = set(m if isinstance(m, str) else m[0] for m in matches)
        if len(uniques) >= 2:
            selected.append(rx)
    return selected


# Extraction des actes individuels à partir du texte complet du RAA
def extract_actes(text: str) -> List[str]:

    lines = text.splitlines()

    # Active les fallbacks seulement si le format standard est absent
    extra_res: List[re.Pattern] = []
    if not _NUM_RE.search(text):
        extra_res = _select_fallback_regexes(text)

    actes = []

    i = 0
    n = len(lines)

    # Parcours ligne par ligne pour identifier les blocs de texte correspondant à chaque arrêté
    while i < n:

        numero = _extract_acte_number_from_line(lines[i], extra_res)

        # Si la ligne ne contient pas de numéro d'arrêté, passer à la suivante
        if not numero:
            i += 1
            continue

        start_block = i + 1

        j = start_block

        # Parcours des lignes suivantes jusqu'à trouver un nouveau numéro d'arrêté ou la fin du texte
        while j < n:

            next_numero = _extract_acte_number_from_line(lines[j], extra_res)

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
