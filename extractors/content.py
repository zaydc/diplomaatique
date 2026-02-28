import re
from typing import List, Dict, Optional

def extract_visas(text: str) -> List[Dict[str, str]]:
    """
    Extrait tous les visas (Vu) du texte.
    Approche par parsing ligne par ligne pour plus de fiabilité.
    """
    visas = []
    lines = text.split('\n')
    
    for line in lines:
        line = line.strip()
        # Approche simple : chercher les lignes qui commencent par "Vu"
        if line.startswith('Vu ') and ';' in line:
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
    
    for line in lines:
        line = line.strip()
        
        # Chercher les débuts d'articles
        if line.startswith('Article 1er') or line.startswith('Article 2') or line.startswith('Article 3') or line.startswith('Article 4') or line.startswith('Article 5') or line.startswith('Article 6'):
            # Sauvegarder l'article précédent s'il y en a un
            if current_article and current_text:
                articles.append({
                    "article": {
                        "titre": current_article,
                        "texte": ' '.join(current_text).strip()
                    }
                })
            
            # Nouvel article
            if ':' in line:
                current_article = line.split(':')[0].replace('Article ', '')
                current_text = [line.split(':', 1)[1].strip()]
            else:
                current_article = line.replace('Article ', '')
                current_text = []
        
        # Continuer à collecter le texte de l'article courant
        elif current_article and line:
            current_text.append(line)
    
    # Ajouter le dernier article
    if current_article and current_text:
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
