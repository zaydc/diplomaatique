import re
from typing import List, Dict, Optional

def _normalize_lines(text: str) -> List[str]:
    """Normalise les lignes : trim, supprime lignes vides, et enlève bruit OCR basique."""
    out: List[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        
        # Supprime numéros de page isolés (ex: "4")
        if re.fullmatch(r"\d{1,3}", line):
            continue
        
        # Supprime lignes de footer/header fréquentes
        FOOTER_HINTS = (
            "Recueil des actes administratifs",
            "_Pref_",
            "Préfecture",
            
        )
        if any(hint in line for hint in FOOTER_HINTS):
            continue
        
        out.append(line)
    
    return out

def extract_visas(text: str) -> List[Dict[str, str]]:
    """
    Extrait tous les visas (Vu).
    Version simple qui fonctionnait sur nos tests.
    """
    visas = []
    lines = _normalize_lines(text)
    
    for line in lines:
        line = line.strip()
        # Approche simple : chercher les lignes qui commencent par "Vu"
        if re.match(r"^Vu\b", line, flags=re.IGNORECASE):
            visas.append({"vu": line})
    
    return visas

def extract_sur(text: str) -> Optional[str]:
    """
    Extrait la section "Sur" de l'arrêté.
    Gère les formats avec et sans deux-points.
    """
    lines = text.split('\n')
    
    for i, line in enumerate(lines):
        if line.strip().startswith('Sur '):
            # Prendre la ligne après "Sur"
            sur_line = line.strip()
            # Enlever "Sur " du début
            sur_line = sur_line[4:].strip()
            # Couper si c'est trop long ou s'il y a le verbe
            if 'arrête' in sur_line:
                sur_line = sur_line.split('arrête')[0].strip()
            return sur_line.rstrip(':;')
    
    return None

def extract_verbe(text: str) -> Optional[str]:
    """
    Extrait le verbe principal de l'arrêté.
    """
    verbes = ["arrête", "décide", "ordonne", "autorise", "constate", "nomme"]
    
    for verbe in verbes:
        pattern = re.compile(rf'\b{verbe}\b', re.IGNORECASE)
        if pattern.search(text):
            return verbe
    
    return None

def extract_considerant(text: str) -> List[str]:
    """
    Extrait les considérants de l'arrêté.
    """
    considerants = []
    # Pattern pour "Considérant" jusqu'au prochain point
    considerant_pattern = re.compile(r'Considérant\s+:?\s*([^\.]+)\.', re.IGNORECASE)
    
    for match in considerant_pattern.finditer(text):
        considerant_text = match.group(1).strip()
        considerants.append(considerant_text)
    
    return considerants

def extract_articles(text: str) -> List[Dict[str, str]]:
    """
    Extrait les articles du dispositif.
    Parsing séquentiel pour gérer les articles multi-lignes.
    """
    articles = []
    lines = text.split('\n')
    
    current_article = None
    current_text = []
    
    article_start_re = re.compile(r"^Article\s+(\d+|1er)\s*:?(.*)$", re.IGNORECASE)

    for line in lines:
        line = line.strip()
        if not line:
            continue

        m = article_start_re.match(line)
        if m:
            if current_article is not None:
                articles.append({
                    "article": {
                        "titre": current_article,
                        "texte": ' '.join(current_text).strip()
                    }
                })

            current_article = m.group(1).strip()
            rest = m.group(2).strip()
            if rest.startswith(":"):
                rest = rest[1:].strip()
            current_text = [rest] if rest else []
            continue

        if current_article is not None:
            current_text.append(line)
    
    # Ajouter le dernier article
    if current_article is not None:
        articles.append({
            "article": {
                "titre": current_article,
                "texte": ' '.join(current_text).strip()
            }
        })
    
    return articles

def extract_dispositif(text: str) -> Dict[str, List]:
    """
    Extrait le dispositif complet avec tous les articles.
    """
    articles = extract_articles(text)
    
    return {
        "articles": articles
    }

def extract_content(text: str) -> Dict[str, any]:
    """
    Extrait tout le contenu juridique (visas, sur, considérant, dispositif).
    """
    return {
        "visas": extract_visas(text),
        "sur": extract_sur(text),
        "verbe": extract_verbe(text),
        "considerant": extract_considerant(text),
        "dispositif": extract_dispositif(text)
    }
