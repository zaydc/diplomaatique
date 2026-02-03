from __future__ import annotations
import re
from typing import List, Dict


_NUM_RE = re.compile(r"\b\d{2}-\d{4}-\d{2}-\d{2}-\d{5}\b")


def _clean_title(raw: str) -> str:
    cleaned = re.sub(r"\(\d+\s*pages?\)\s*Page\s*\d+", "", raw, flags=re.I)
    return re.sub(r"\s+", " ", cleaned).strip(" -—–\t\r\n")


def extract_title_pages(text: str) -> List[Dict[str, str]]:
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
        if numero in seen:
            i += 1
            continue
        seen.add(numero)
        title_parts: list[str] = []

        remainder = line[match.end() :].strip(" -—–:")
        if remainder:
            title_parts.append(remainder)
        j = i + 1
        while j < n and len(title_parts) < 3:
            nxt = lines[j].strip()
            if (
                not nxt
                or _NUM_RE.search(nxt)
                or re.fullmatch(r"\d+", nxt)
            ):
                break
            title_parts.append(nxt)
            j += 1

        titre = _clean_title(" ".join(title_parts))
        results.append({"numero": numero, "titre": titre})

        i = max(j, i + 1)

    return results
