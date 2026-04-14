import re
from typing import List, Dict, Optional, Any

def _header_block(text: str) -> str:
    """
    Elle permet de recuperer uniquement le bloc d'entete de l'arrete.
    Dans ce bloc on trouve generalement les services, directions, etc, on s'arrete avant les "Vu", "Sur", "Article"
    """

    lines = text.splitlines()
    stop_re = re.compile(r"^(Vu\b|Sur\b|ARR\s*Ê\s*TE\b|ARRÊTE\b|Article\s+\d+|Article\s+1er)", re.IGNORECASE)
    out: List[str] = []
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if stop_re.search(s):
            break
        out.append(s)
    return "\n".join(out)


def extract_type(text: str) -> Optional[str]:
    """
    Extrait le type d'arrete (arrete, ordre du jour, decision...).
    L'idee est de scanner le texte a la recherche de quelques types les plus courants
    et de renvoyer une version standard par ex toujours : "arrete"
    """

    types_arrêtes = [
        "arrêté préfectoral",
        "arrêté",
        "ordre du jour",
        "décision",
        "convention",
        "protocole d'accord",
        "délibération",
    ]

    # permet d'avoir une recherche insensible a la casse
    text_lower = text.lower()
    for type_arr in types_arrêtes:
        if type_arr in text_lower:
            if "arrêté" in type_arr:
                return "arrêté"
            elif "ordre du jour" in type_arr:
                return "ordre du jour"
            else:
                return type_arr
    return None

def extract_date_arrete(text: str) -> Optional[str]:
    """
    Extrait la date de l'arrete au format YYY-MM-DD
    """

    date_pattern1 = re.compile(r"Fait à [^.]+, le (\d{1,2})\s+(\w+)\s+(\d{4})", re.IGNORECASE)
    date_pattern2 = re.compile(r"(\d{1,2})[/\s](\w+)[/\s](\d{4})", re.IGNORECASE)
    date_pattern3 = re.compile(r"le\s+(\d{1,2})\s+(\w+)\s+(\d{4})", re.IGNORECASE)
    mois_map = {
        "janvier": "01", "février": "02", "mars": "03", "avril": "04",
        "mai": "05", "juin": "06", "juillet": "07", "août": "08",
        "septembre": "09", "octobre": "10", "novembre": "11", "décembre": "12",
    }
    for pattern in [date_pattern1, date_pattern2, date_pattern3]:
        match = pattern.search(text)
        if match:
            jour, mois, annee = match.groups()
            if mois.lower() in mois_map:
                mois_num = mois_map[mois.lower()]
            elif mois.isdigit():
                mois_num = mois.zfill(2)
            else:
                continue
            jour_num = jour.zfill(2)
            return f"{annee}-{mois_num}-{jour_num}"
    return None

def extract_auteur(text: str) -> Optional[str]:
    """
    Extrait l'auteur de l'arrete.
    """
    auteur_patterns = [
        r"(le\s+préf[eé]t\s+[^,\n]+)",
        r"(la\s+préf[eè]te\s+[^,\n]+)",
        r"(le\s+sous-préf[eé]t\s+[^,\n]+)",
        r"(la\s+sous-préf[eè]te\s+[^,\n]+)",
        r"(le\s+secrétaire\s+général\s+[^,\n]+)",
        r"(la\s+secrétaire\s+générale\s+[^,\n]+)",
        r"(le\s+directeur\s+[^,\n]+)",
        r"(la\s+directrice\s+[^,\n]+)",
        r"(le\s+maire\s+[^,\n]+)",
    ]
    # On se limite a l'entete de l'arrete pour trouver l'auteur
    header = text[:2000]
    for pattern in auteur_patterns:
        match = re.search(pattern, header, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return None

def extract_service(text: str) -> List[Dict[str, str]]:
    """
    Extrait les services ou bureaux cités dans l'entete de l'arrete.
    """
    services: List[Dict[str, str]] = []
    header = _header_block(text)
    service_patterns = [
        r"(direction\s+régionale\s+[^,\n]+)",
        r"(bureau\s+des\s+[^,\n]+)",
        r"(service\s+départemental\s+[^,\n]+)",
        r"(secrétariat\s+général[^,\n]*)",
        r"(direction\s+[^,\n]+)",
        r"(service\s+[^,\n]+)",
    ]

    for pattern in service_patterns:
        matches = re.findall(pattern, header, re.IGNORECASE)
        for match in matches:
            service_name = match.strip()
            service_name = re.sub(r"\s{2,}", " ", service_name)
            service_name = re.sub(r"([A-Z])([A-Z][a-z])", r"\1 \2", service_name)

            if len(service_name) > 120:
                continue

            if re.search(r"\b(article|arr[êe]te|vu|consid[ée]rant)\b", service_name, re.IGNORECASE):
                continue

            if "bureau" in service_name.lower():
                services.append({"bureau": service_name})

            elif "direction" in service_name.lower():
                services.append({"direction": service_name})

            elif "service" in service_name.lower():
                services.append({"service": service_name})

            elif "secrétariat" in service_name.lower():
                services.append({"bureau": service_name})

    unique_services: List[Dict[str, str]] = []
    seen = set()
    for service in services:
        service_key = list(service.values())[0]
        if service_key not in seen:
            unique_services.append(service)
            seen.add(service_key)
    return unique_services



def extract_signataire(text: str) -> Optional[str]:

    # On regarde a la fin du document
    tail = text[-1200:]

    # Cas classique : "Signé Nom Prenom"
    matches = re.findall(
        r"Sign[eé][^\n]*?([A-Z][a-zà-ÿ\-]+(?:\s+[A-Z][A-Z\-]+))",
        tail
    )
    if matches:
        return matches[-1]

    # Découpage ligne par ligne pour analyser le bloc où se trouve le signataire
    lines = [l.strip() for l in tail.splitlines() if l.strip()]

    # On cherche la ligne qui contient le mot "sign"
    for i, line in enumerate(lines):
        if "sign" in line.lower():
            # On regarde la/les lignes d'apres pour trouver le nom prenom
            for j in range(i+1, min(i+8, len(lines))):
                candidate = lines[j]

                # On ignore les mots clés type "Le Préfet", "La secrétaire" etc
                if candidate.lower().startswith(("le ", "la ", "pour ", "par ")) or re.search(r"(secrétaire|directeur|préfet|chef|service)", candidate, re.IGNORECASE):
                    continue

                # On ignore les lignes où y'a des dates ou chiffres
                if re.search(r"\d{4}", candidate) or "," in candidate:
                    continue

                # On ignore les phrases trop longues
                if len(candidate) > 60:
                    continue

                # Si ca ressemble à un nom :
                if len(candidate.split()) >= 2:
                    return candidate

    matches = re.findall(
        r"([A-Z][a-zà-ÿ\-]+(?:\s+(?:[A-Z][A-Z\-]+|du|de|d'))+)",
        tail
    )

    # On parcourt à l'envers pour prendre les dernieres lignes du doc car le signataire est souvent a la fin 
    for m in reversed(matches):

        # On ignore les éléments contenant des chiffres
        if re.search(r"\d", m):
            continue

        if m.lower().startswith(("moulins", "article", "préfecture")):
            continue

        if m.lower().startswith(("renault", "iveco", "daf", "nissan", "garage")):
            continue

        if re.search(r"(département|préfecture|service|direction)", m, re.IGNORECASE):
            continue

        return m

    return None


def extract_lieu(text: str) -> Optional[str]:
    """
    Extrait le lieu de signature.
    """
    lieu_pattern1 = re.compile(r"Fait à\s+([A-Z][a-zàâäéèêëïîôöùû\s-]+)", re.IGNORECASE)
    lieu_pattern2 = re.compile(r"([A-Z][a-zàâäéèêëïîôöùû\s-]+)\s*,\s*le\s+\d{1,2}", re.IGNORECASE)
    for pattern in [lieu_pattern1, lieu_pattern2]:
        match = pattern.search(text)
        if match:
            return match.group(1).strip()
    return None

def extract_annexes(text: str) -> list:
    """
    Extrait les annexes d'un texte d'arrêté.
    """
    annexes = []
    pattern = re.compile(r'^\s*(A\s*N\s*N\s*E\s*X\s*E\s*S?|ANNEXES?)\b(.*)$', re.MULTILINE | re.IGNORECASE)
    matches = list(pattern.finditer(text))
    if not matches:
        return annexes
    for i, match in enumerate(matches):
        start_idx = match.end()
        suffix = match.group(2).strip()
        titre = "Annexe" + (f" {suffix}" if suffix else "")
        end_idx = matches[i+1].start() if i + 1 < len(matches) else len(text)
        contenu = text[start_idx:end_idx].strip()
        if len(contenu) > 15:
            annexes.append({"titre": titre, "contenu": contenu})
    return annexes

def extract_details(text: str, prefecture_id: Optional[str] = None, prefecture_name: Optional[str] = None) -> Dict[str, Any]:
    """
    Regroupe tous les details administratifs extraits d'un arrete.
    """
    return {
        "type": extract_type(text),
        "dateArrete": extract_date_arrete(text),
        "auteur": extract_auteur(text),
        "service": extract_service(text),
        "signataire": extract_signataire(text),
        "lieu": extract_lieu(text),
        "logo_url": None,
    }