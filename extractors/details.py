import re
from typing import List, Dict, Optional, Any


def _header_block(text: str) -> str:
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
    Extrait le type d'arrêté (arrêté, ordre du jour, etc.).
    Cherche dans le titre et le texte.
    """
    # Types courants d'arrêtés
    types_arrêtes = [
        "arrêté préfectoral",
        "arrêté", 
        "ordre du jour",
        "décision",
        "convention",
        "protocole d'accord",
        "délibération"
    ]
    
    text_lower = text.lower()
    
    for type_arr in types_arrêtes:
        if type_arr in text_lower:
            # Retourne le type standardisé
            if "arrêté" in type_arr:
                return "arrêté"
            elif "ordre du jour" in type_arr:
                return "ordre du jour"
            else:
                return type_arr
    
    return None

def extract_date_arrete(text: str) -> Optional[str]:
    """
    Extrait la date de l'arrêté.
    Cherche les formats : "Fait à [ville] le [date]" ou "[date]"
    """
    # Pattern pour "Fait à Bourg en Bresse, le 02 avril 2025"
    date_pattern1 = re.compile(r'Fait à [^.]+, le (\d{1,2})\s+(\w+)\s+(\d{4})', re.IGNORECASE)
    # Pattern pour date simple "02/04/2025" ou "2 avril 2025"
    date_pattern2 = re.compile(r'(\d{1,2})[/\s](\w+)[/\s](\d{4})', re.IGNORECASE)
    # Pattern pour "le 02 avril 2025"
    date_pattern3 = re.compile(r'le\s+(\d{1,2})\s+(\w+)\s+(\d{4})', re.IGNORECASE)
    
    for pattern in [date_pattern1, date_pattern2, date_pattern3]:
        match = pattern.search(text)
        if match:
            jour, mois, annee = match.groups()
            # Mapping des mois
            mois_map = {
                'janvier': '01', 'février': '02', 'mars': '03', 'avril': '04',
                'mai': '05', 'juin': '06', 'juillet': '07', 'août': '08',
                'septembre': '09', 'octobre': '10', 'novembre': '11', 'décembre': '12'
            }
            
            # Si le mois est en lettres
            if mois.lower() in mois_map:
                mois_num = mois_map[mois.lower()]
            else:
                mois_num = mois.zfill(2)
            
            jour_num = jour.zfill(2)
            return f"{annee}-{mois_num}-{jour_num}"
    
    return None

def extract_auteur(text: str) -> Optional[str]:
    """
    Extrait l'auteur de l'arrêté.
    Cherche "le préfet de", "la préfète", etc.
    """
    # Pattern pour "le préfet du Val-de-Marne"
    auteur_pattern = re.compile(r'(le\s+préf[eé]t\s+de\s+[^,\n]+)', re.IGNORECASE)
    # Pattern pour "La préfète"
    auteur_pattern2 = re.compile(r'(la\s+préf[eè]te[^,\n]*)', re.IGNORECASE)
    # Pattern pour "Le maire"
    auteur_pattern3 = re.compile(r'(le\s+maire\s+[^,\n]+)', re.IGNORECASE)
    
    for pattern in [auteur_pattern, auteur_pattern2, auteur_pattern3]:
        match = pattern.search(text)
        if match:
            return match.group(1).strip()
    
    return None

def extract_service(text: str) -> List[Dict[str, str]]:
    """
    Extrait les services/bureaux mentionnés.
    Cherche "Direction", "Bureau", "Service", etc.
    """
    services = []

    header = _header_block(text)
    
    # Patterns pour différents types de services
    service_patterns = [
        r'(direction\s+régionale\s+[^,\n]+)',
        r'(bureau\s+des\s+[^,\n]+)',
        r'(service\s+départemental\s+[^,\n]+)',
        r'(secrétariat\s+général[^,\n]*)',
        r'(direction\s+[^,\n]+)',
        r'(service\s+[^,\n]+)'
    ]
    
    for pattern in service_patterns:
        matches = re.findall(pattern, header, re.IGNORECASE)
        for match in matches:
            service_name = match.strip()
            if len(service_name) < 6:
                continue
            if re.search(r"\b(article|arr[êe]te|vu|consid[ée]rant)\b", service_name, re.IGNORECASE):
                continue
            # Déterminer si c'est un bureau, direction, etc.
            if 'bureau' in service_name.lower():
                services.append({"bureau": service_name})
            elif 'direction' in service_name.lower():
                services.append({"direction": service_name})
            elif 'service' in service_name.lower():
                services.append({"service": service_name})
            elif 'secrétariat' in service_name.lower():
                services.append({"bureau": service_name})
    
    # Éviter les doublons
    unique_services = []
    seen = set()
    for service in services:
        service_key = list(service.values())[0]
        if service_key not in seen:
            unique_services.append(service)
            seen.add(service_key)
    
    return unique_services

def extract_signataire(text: str) -> Optional[str]:
    """
    Extrait le signataire de l'arrêté.
    Cherche "Pour le préfet", "Le maire", etc.
    """
    signed = re.search(r"\bSIGNE\s+([A-ZÀÂÄÉÈÊËÏÎÔÖÙÛÜÇ][A-Za-zÀ-ÖØ-öø-ÿ'\-]+\s+[A-ZÀÂÄÉÈÊËÏÎÔÖÙÛÜÇ][A-Za-zÀ-ÖØ-öø-ÿ'\-]+)\b", text)
    if signed:
        return signed.group(1).strip()

    signataire_pattern = re.compile(r'Pour\s+le\s+pr\u00e9f[e\u00e9]t\s+et\s+par\s+d\u00e9l\u00e9gation\s+([^\n]+)', re.IGNORECASE)
    match = signataire_pattern.search(text)
    if match:
        return match.group(1).strip()

    m2 = re.search(r"\b(Le|La)\s+(pr\u00e9fet|pr\u00e9f\u00e8te)\b[^\n]*\n(?:Pour\s+le\s+(?:pr\u00e9fet|pr\u00e9f\u00e8te)[^\n]*\n)?([^\n]{3,80})", text, re.IGNORECASE)
    if m2:
        cand = m2.group(3).strip()
        if not re.search(r"\b(article|maire|charg\u00e9s\b)", cand, re.IGNORECASE):
            return cand

    signataire_pattern2 = re.compile(r'(le\s+maire[^,\n]*)', re.IGNORECASE)
    match = signataire_pattern2.search(text)
    if match:
        return match.group(1).strip()

    signataire_pattern3 = re.compile(r'([A-Z][a-z]+\s+[A-Z][a-z]+)', re.IGNORECASE)
    match = signataire_pattern3.search(text)
    if match:
        return match.group(1).strip()
    
    return None

def extract_lieu(text: str) -> Optional[str]:
    """
    Extrait le lieu de signature.
    Cherche "Fait à [ville]" ou en fin de document.
    """
    # Pattern pour "Fait à Bourg en Bresse"
    lieu_pattern1 = re.compile(r'Fait à\s+([A-Z][a-zàâäéèêëïîôöùû\s-]+)', re.IGNORECASE)
    # Pattern pour ville en fin de document
    lieu_pattern2 = re.compile(r'([A-Z][a-zàâäéèêëïîôöùû\s-]+)\s*,\s*le\s+\d{1,2}', re.IGNORECASE)
    
    for pattern in [lieu_pattern1, lieu_pattern2]:
        match = pattern.search(text)
        if match:
            return match.group(1).strip()
    
    return None

def extract_details(text: str) -> Dict[str, Any]:
    """
    Extrait tous les détails administratifs de l'arrêté.
    """
    return {
        "type": extract_type(text),
        "dateArrete": extract_date_arrete(text),
        "auteur": extract_auteur(text),
        "service": extract_service(text),
        "signataire": extract_signataire(text),
        "lieu": extract_lieu(text)
    }
