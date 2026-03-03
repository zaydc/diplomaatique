from __future__ import annotations
import re
from typing import List, Dict


# Regex de reconnaissance des numéros complets d'arrêtés dans le RAA
_NUM_RE = re.compile(r"\b\d{2}-\d{4}-\d{2}-\d{2}-\d{5}\b")


def _clean_title(raw: str) -> str:
    """
    Nettoie un titre brut extrait des pages de titre.

    Supprime les informations techniques du sommaire :
        "(4 pages) Page 12"
    Compresse les espaces/retours à la ligne pour obtenir
    une chaîne propre sans caractères de séparation superflus.
    """
    cleaned = re.sub(r"\(\d+\s*pages?\)\s*Page\s*\d+", "", raw, flags=re.I)
    return re.sub(r"\s+", " ", cleaned).strip(" -—–\t\r\n")


def extract_title_pages(text: str) -> List[Dict[str, str]]:
    """
    Parcourt le texte à la recherche des pages de titre des arrêtés.

    Lorsqu'un numéro d'arrêté est détecté, récupère le reste
    de la ligne et les lignes suivantes pour reconstruire un titre complet.
    Permet de compléter ou corriger les titres issus du sommaire.
    """
    lines = text.splitlines()
    results: List[Dict[str, str]] = []
    seen: set[str] = set()
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        match = _NUM_RE.search(line)
        if not match:
            i += 1
            continue

        numero = match.group()
        # Ignore les numéros déjà traités pour éviter les doublons
        if numero in seen:
            i += 1
            continue
        seen.add(numero)
        title_parts: list[str] = []

        # Extraction du contenu après le numéro sur la même ligne
        remainder = line[match.end() :].strip(" -—–:")
        if remainder:
            title_parts.append(remainder)

        # Recherche sur 1-2 lignes suivantes pour compléter le titre
        j = i + 1
        while j < n and len(title_parts) < 3:
            nxt = lines[j].strip()
            if not nxt or _NUM_RE.search(nxt) or re.fullmatch(r"\d+", nxt):
                break
            title_parts.append(nxt)
            j += 1

        titre = _clean_title(" ".join(title_parts))
        results.append({"numero": numero, "titre": titre})

        # Avancement d'au moins une ligne, ou jusqu'à la fin du bloc
        i = max(j, i + 1)

    return results
