import re
from typing import List, Dict, Optional, Tuple


# Identifiant d'acte format standard : "1-2024-05-20-00001" ou "2A-..."
_ACT_ID_PATTERN = re.compile(r"\b(\d{1,2}[AB]?|2[AB])-(\d{4}-\d{2}-\d{2}-\d{5})\b")

# Formats de numéros d'arrêté non standards (fallback, cf. actes.py)
_FALLBACK_ID_PATTERNS = [
    re.compile(r"\b([A-Z]{2,6}-\d{4}-\d{1,3}-\d{1,4})\b"),
    re.compile(r"\b(\d{4}-[A-Z]{2,6}-[A-Z]{2,6}-\d{3,5})\b"),
    re.compile(r"n[°ºo]\s*(\d{4}-\d{2,5})\b", re.IGNORECASE),
]

# Pagination standard : "(4 pages) Page 12"
_PAGE_INFO_PATTERN = re.compile(r"\((\d+) pages?\).*?Page (\d+)", re.IGNORECASE)
# Pagination simplifiée : numéro de page isolé en fin de ligne (pref68 et assimilés)
_TRAILING_PAGE_PATTERN = re.compile(r"\s(\d{1,4})\s*$")


def _find_act_number(line: str, extra: List[re.Pattern]) -> Optional[Tuple[str, int]]:
    """Retourne (numero, position) ou None. Cherche standard puis fallbacks."""
    m = _ACT_ID_PATTERN.search(line)
    if m:
        return m.group(), m.start()
    for rx in extra:
        m = rx.search(line)
        if m:
            return (m.group(1) if m.groups() else m.group(0)), m.start()
    return None


def _select_fallback_patterns(text: str) -> List[re.Pattern]:
    """Active un fallback seulement si le format standard est absent et ≥2 occurrences."""
    if _ACT_ID_PATTERN.search(text):
        return []
    selected: List[re.Pattern] = []
    for rx in _FALLBACK_ID_PATTERNS:
        matches = rx.findall(text)
        uniques = {m if isinstance(m, str) else m[0] for m in matches}
        if len(uniques) >= 2:
            selected.append(rx)
    return selected


def clean_title(full_text: str, act_number: str, page_match) -> str:
    """Isole le titre entre le numéro d'acte et la pagination."""
    title = full_text
    start_idx = full_text.find(act_number)
    end_idx = page_match.start()
    if start_idx != -1 and end_idx != -1:
        title = full_text[start_idx + len(act_number) : end_idx].strip(" -:\n")
    return title


def _clean_title_trailing(full_text: str, act_number: str, page_start: int) -> str:
    """Variante de clean_title pour pagination simplifiée (numéro de page isolé)."""
    start_idx = full_text.find(act_number)
    if start_idx == -1 or page_start == -1:
        return full_text
    return full_text[start_idx + len(act_number) : page_start].strip(" -:\n")


def _finalize(current_act: Dict[str, Optional[str]], buffer: List[str],
              entries: List[Dict[str, Optional[str]]], allow_trailing_fallback: bool) -> None:
    """Tente de compléter l'entrée de sommaire courante et l'ajoute si valide."""
    full_text = " ".join(buffer).strip()
    page_match = _PAGE_INFO_PATTERN.search(full_text)
    if page_match:
        current_act["nb_pages"] = int(page_match.group(1))
        current_act["page_debut"] = int(page_match.group(2))
        current_act["titre"] = clean_title(full_text, current_act["numero"], page_match)
        entries.append(current_act)
        return
    if not allow_trailing_fallback:
        return
    # Fallback : page isolée en fin de texte (sans nb_pages)
    trailing = _TRAILING_PAGE_PATTERN.search(full_text)
    if trailing:
        current_act["nb_pages"] = None
        current_act["page_debut"] = int(trailing.group(1))
        current_act["titre"] = _clean_title_trailing(full_text, current_act["numero"], trailing.start())
        entries.append(current_act)


def extract_summary(text: str) -> List[Dict[str, Optional[str]]]:
    """
    Extrait le sommaire du RAA sous forme de liste de dictionnaires.

    Chaque entrée contient : numéro, titre, nb_pages, page_debut.
    Supporte les formats standard et les formats fallback (pref68, etc.).
    """
    lines = text.splitlines()
    entries: List[Dict[str, Optional[str]]] = []
    buffer: List[str] = []
    current_act: Optional[Dict[str, Optional[str]]] = None

    extra_patterns = _select_fallback_patterns(text)
    # Fallback "page isolée" : activé uniquement si le RAA n'utilise pas le format
    # standard (sinon il désaligne le couplage positionnel dans diplomaatique.py)
    allow_trailing = bool(extra_patterns)

    for raw_line in lines:
        line = raw_line.strip()
        found = _find_act_number(line, extra_patterns)

        if found:
            if current_act and buffer:
                _finalize(current_act, buffer, entries, allow_trailing)

            act_number, _ = found
            current_act = {
                "numero": act_number,
                "titre": "",
                "nb_pages": None,
                "page_debut": None,
            }
            buffer = [line]
        elif current_act:
            buffer.append(line)

    if current_act and buffer:
        _finalize(current_act, buffer, entries, allow_trailing)

    return entries
