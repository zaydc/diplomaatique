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


# Mots-cles juridiques qui marquent le corps d'un vrai acte (pas une entree de sommaire)
_LEGAL_KEYWORDS_RE = re.compile(r"\b(Vu|Consid[ée]rant|ARR[ÊE]TE|D[ÉE]CIDE)\b", re.IGNORECASE)

# Nombre de lignes à inspecter après un numéro pour chercher des mots-clés juridiques
_LOOKAHEAD_LINES = 15


def _is_real_acte_start(lines: List[str], idx: int, extra_res: Optional[List[re.Pattern]] = None) -> bool:
    """
    Verifie qu'un numero d'acte trouve a la ligne `idx` correspond bien au debut
    du vrai texte de l'arrete (et non une entree de sommaire).

    On regarde les _LOOKAHEAD_LINES lignes suivantes. Si on rencontre un autre
    numero d'acte avant un mot-cle juridique, c'est une entree de sommaire
    (les entrees de sommaire sont toujours suivies par l'entree suivante).
    Si on trouve un mot-cle juridique (Vu, Considerant, ARRETE, DECIDE) avant
    un nouveau numero, c'est un vrai acte.
    """
    end = min(idx + 1 + _LOOKAHEAD_LINES, len(lines))
    for k in range(idx + 1, end):
        line = lines[k]
        # Autre numero d'acte rencontre en premier -> entree de sommaire
        if _extract_acte_number_from_line(line, extra_res):
            return False
        # Mot-cle juridique rencontre en premier -> vrai acte
        if _LEGAL_KEYWORDS_RE.search(line):
            return True
    return False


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

        # Filtrage sommaire : on ignore les numeros qui ne sont pas suivis
        # de mots-cles juridiques dans les lignes suivantes (entrees de sommaire)
        if not _is_real_acte_start(lines, i, extra_res):
            i += 1
            continue

        start_block = i + 1

        j = start_block

        # Parcours des lignes suivantes jusqu'à trouver un nouveau numéro d'arrêté ou la fin du texte
        while j < n:

            next_numero = _extract_acte_number_from_line(lines[j], extra_res)

            # Si un nouveau numero different est trouve ET qu'il marque un vrai
            # debut d'acte, on cloture le bloc courant
            if next_numero and next_numero != numero and _is_real_acte_start(lines, j, extra_res):
                break

            j += 1

        end_block = j

        # Extraction du bloc de texte correspondant à l'arrêté actuel
        acte_text = "\n".join(lines[start_block:end_block])

        actes.append(acte_text)

        i = end_block

    return actes
