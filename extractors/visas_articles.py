import re
from typing import List, Dict, Optional


def _normalize_lines(text: str) -> List[str]:
    """
    Normalise les lignes du texte avant analyse.
    
    Supprime les éléments parasites pour optimiser l'extraction :
    - lignes vides,
    - numéros de page isolés (ex: "4"),
    - en-têtes/pieds de page standards des RAA.
    """
    out: List[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue

        # Suppression des numéros de page isolés (ex: "4")
        if re.fullmatch(r"\d{1,3}", line):
            continue

        # Suppression des en-têtes/pieds de page fréquents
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
    Extrait tous les visas ("Vu ...") présents dans l'arrêté.
    """
    visas: List[Dict[str, str]] = []
    
    # CORRECTION 1 : Séparer les visas collés horizontalement par l'OCR
    # On ajoute un saut de ligne devant chaque "Vu" précédé d'un point-virgule
    text = re.sub(r"([;])\s*(Vu\b)", r"\1\n\2", text, flags=re.IGNORECASE)
    
    lines = _normalize_lines(text)
    current_visa: Optional[str] = None

    visa_start_pattern = re.compile(r"^\W*vu\b", re.IGNORECASE)
    visa_stop_pattern = re.compile(r"^\W*(sur\b|arr[êe]te\b|d[ée]cide\b|article\s+\d+|article\s+1er)", re.IGNORECASE)

    for line in lines:
        line_clean = line.strip()
        if not line_clean:
            continue

        if visa_start_pattern.match(line_clean):
            # Nouveau visa : on sauvegarde le précédent s'il contient des infos
            # CORRECTION 2 : On ignore les visas qui ne contiennent que le mot "Vu" (len <= 3)
            if current_visa is not None and len(current_visa.strip()) > 3:
                visas.append({"visa": current_visa.strip()})
            current_visa = line_clean

        elif current_visa is not None:
            if visa_stop_pattern.match(line_clean):
                if len(current_visa.strip()) > 3:
                    visas.append({"visa": current_visa.strip()})
                current_visa = None
            else:
                # Ajout de la ligne au visa en cours (permet de recoller le texte aux "Vu" isolés)
                current_visa += " " + line_clean
        else:
            match = re.search(r"\bVu\b", line_clean, re.IGNORECASE)
            if match:
                current_visa = line_clean[match.start() :].strip()

    # Ajout du tout dernier visa s'il existe et est valide
    if current_visa is not None and len(current_visa.strip()) > 3:
        visas.append({"visa": current_visa.strip()})

    return visas

def extract_sur(text: str) -> Optional[str]:
    """
    Extrait la phrase introductive "Sur ...".

    Cette phrase établit la transition entre les visas et le verbe principal.
    Conserve uniquement le contenu après "Sur" et avant le verbe d'action.
    """
    lines = text.split("\n")

    for line in lines:
        line_clean = line.strip()
        # .lower() permet de capturer "SUR " ou "Sur "
        if line_clean.lower().startswith("sur "):
            sur_line = line_clean[4:].strip()
            # Troncature si le verbe apparaît sur la même ligne
            sur_line = re.split(r"(?i)arr[êe]te|d[ée]cide", sur_line)[0].strip()
            return sur_line.rstrip(":;")

    return None


def extract_verbe(text: str) -> Optional[str]:
    """
    Extrait le verbe principal de l'arrêté (Arrête, Décide, Ordonne...).

    Gère les variations OCR (sans accents) et normalise la sortie
    avec majuscule initiale et accents corrects.
    """
    # Dictionnaire des variantes OCR et leur forme normalisée
    verbes_regex = {
        r"arr[êe]te": "Arrête",
        r"d[é|e]cide": "Décide",
        r"ordonne": "Ordonne",
        r"autorise": "Autorise",
        r"constate": "Constate",
        r"nomme": "Nomme",
        r"approuve": "Approuve",
    }

    for pattern, verbe_propre in verbes_regex.items():
        if re.search(rf"\b{pattern}\b", text, re.IGNORECASE):
            return verbe_propre

    return None


def extract_considerant(text: str) -> List[str]:
    """
    Extrait la liste des "Considérant ..." d'un arrêté.

    Capture le texte suivant "Considérant" jusqu'au prochain point-virgule final,
    en gérant les points-virgules internes et les retours à la ligne OCR.
    """
    considerants: List[str] = []
    
    # Normalisation du texte : séparer les considérants collés aux visas
    text = re.sub(r"(Vu[^;]*;)\s*(Consid[eéèê]rant)", r"\1\n\2", text, flags=re.IGNORECASE)
    
    # Pattern amélioré : capture jusqu'au point-virgule final (suivi de fin de ligne ou autre structure)
    # Accepte "Considérant" ou "CONSIDERANT" (avec ou sans accent)
    considerant_pattern = re.compile(
        r"Consid[eéèê]rant\s*:?\s*(.+?)(?=;\s*(?:Sur\s+|ARR[ÊE]TE|Article\s+|$))", 
        re.IGNORECASE | re.DOTALL
    )

    for match in considerant_pattern.finditer(text):
        considerant_text = match.group(1).strip()
        # Nettoyage des retours à la ligne OCR pour une phrase propre
        considerant_text = re.sub(r"\s+", " ", considerant_text)
        # Suppression du point-virgule final s'il reste
        considerant_text = considerant_text.rstrip(";")

        if considerant_text and len(considerant_text) > 3:  # Éviter les considérants trop courts
            considerants.append({"considerant": considerant_text})

    # Si aucun considérant trouvé avec le pattern complexe, essayer un pattern plus simple
    if not considerants:
        simple_pattern = re.compile(r"Consid[eéèê]rant\s*:?\s*([^;\n]+(?:;[^;\n]*)*)", re.IGNORECASE)
        for match in simple_pattern.finditer(text):
            considerant_text = match.group(1).strip()
            considerant_text = re.sub(r"\s+", " ", considerant_text).rstrip(";")
            if considerant_text and len(considerant_text) > 3:
                considerants.append({"considerant": considerant_text})

    return considerants


def extract_articles(text: str) -> List[Dict[str, str]]:
    """
    Extrait les articles (dispositif) d'un arrêté.

    Robuste aux collages OCR typiques :
        "ARRÊTEArticle 1:" / "Article1:" / "ARTICLE 1 :"
    Gère également les variantes "1er".
    """
    # 0) Normalisation OCR : séparation de 'Article' collé au texte précédent
    #    Ex: "l'habitation.Article 2" -> "l'habitation.\nArticle 2"
    #    On évite de couper les références internes
    text = re.sub(r"([.;:!\d])(\s*Article\s+(?:1er|\d+)\s*[:\-])", r"\1\n\2", text, flags=re.IGNORECASE)

    # 1) Normalisation OCR : séparation 'ARRÊTE/ARRETE' collé à 'Article'
    #    On insere un saut de ligne entre 'ARRÊTE' et 'Article' pour bien separer les tokens.
    text = re.sub(r"(ARR[ÊE]TE)\s*(Article)\b", r"\1\n\2", text, flags=re.IGNORECASE)

    # 2) Normalisation : 'Article1' -> 'Article 1'
    #    On ajoute un espace entre 'Article' et le numero si l'OCR les a colles.
    text = re.sub(r"\b(Article)\s*(\d+|1er)\b", r"\1 \2", text, flags=re.IGNORECASE)

    # 3) Standardisation des deux-points
    #    On standardise les deux-points pour avoir un format coherent.
    text = re.sub(r"\bArticle\s+(1er|\d+)\s*:\s*", r"Article \1 : ", text, flags=re.IGNORECASE)

    # Nettoyage des lignes vides et espacement
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    # Regex de détection de début d'article
    # Accepte : 'ARRÊTE Article 1 :', 'Article 1 :', 'ARRETEArticle 1', etc.
    start_re = re.compile(
        r"^(?:ARR\s*Ê\s*TE|ARRÊTE|ARRETE)?\s*Article\s+(1er|\d+)\s*(?::|-)?\s*(.*)$",
        re.IGNORECASE,
    )

    articles: List[Dict[str, str]] = []
    current_num: Optional[str] = None
    current_txt: List[str] = []

    # Fonction interne de finalisation d'article
    def flush() -> None:
        nonlocal current_num, current_txt
        if current_num is not None:
            articles.append(
                {
                    "article": {
                        "titre": str(current_num),
                        "texte": " ".join(current_txt).strip(),
                    }
                }
            )
        current_num = None
        current_txt = []

    # Pattern d'arrêt : voies de recours (ne doit pas être absorbé par le dernier article)
    recours_stop = re.compile(
        r"voies?\s+(?:et\s+)?d[ée]lais?\s+de\s+recours|recours\s+(?:gracieux|hi[ée]rarchique|contentieux)",
        re.IGNORECASE,
    )

    # Parcours séquentiel du texte normalisé
    for line in lines:
        if recours_stop.search(line):
            flush()
            break

        m = start_re.match(line)
        if m:
            # Détection nouvel article -> sauvegarde de l'ancien
            flush()
            current_num = m.group(1)  # numéro de l'article
            first = m.group(2).strip()  # reste de la ligne après le ':'
            if first:
                current_txt.append(first)
            continue

        # Accumulation des lignes si dans un article
        if current_num is not None:
            current_txt.append(line)

    # Finalisation du dernier article
    flush()
    return articles


def extract_voies_recours(text: str) -> List[Dict[str, str]]:
    """
    Extrait le bloc 'Voies et délais de recours' d'un arrêté.
    Capture les recours gracieux, hiérarchique et contentieux.
    """
    voies: List[Dict[str, str]] = []

    section_start = re.search(
        r"voies?\s+(?:et\s+)?d[ée]lais?\s+de\s+recours",
        text, re.IGNORECASE,
    )
    if not section_start:
        return voies

    bloc = text[section_start.start():]

    for recours_type, pattern in [
        ("gracieux",     r"recours\s+gracieux[^:]*:?\s*(.*?)(?=recours\s+(?:hi[ée]rarchique|contentieux)|\Z)"),
        ("hiérarchique", r"recours\s+hi[ée]rarchique[^:]*:?\s*(.*?)(?=recours\s+(?:gracieux|contentieux)|\Z)"),
        ("contentieux",  r"recours\s+contentieux[^:]*:?\s*(.*?)(?=recours\s+(?:gracieux|hi[ée]rarchique)|\Z)"),
    ]:
        m = re.search(pattern, bloc, re.IGNORECASE | re.DOTALL)
        if m:
            content = re.sub(r"\s+", " ", m.group(1)).strip().rstrip(";.,")
            if len(content) > 5:
                voies.append({"type": recours_type, "texte": content})

    return voies


def extract_dispositif(text: str) -> Dict[str, List]:
    """
    Construit la structure complète du dispositif.

    Pour l'instant contient uniquement la liste des articles,
    mais extensible pour d'autres éléments si nécessaire.
    """
    articles = extract_articles(text)

    return {
        "articles": articles,
    }


def extract_content(text: str) -> Dict[str, any]:
    """
    Point d'entrée principal pour l'analyse juridique d'un arrêté.

    Agrège l'ensemble des éléments structurés :
    - visas,
    - phrase "Sur...",
    - verbe principal (Arrête, Décide, etc.),
    - considérants,
    - dispositif (articles).
    """
    return {
        "visas": extract_visas(text),
        "sur": extract_sur(text),
        "verbe": extract_verbe(text),
        "considerant": extract_considerant(text),
        "dispositif": extract_dispositif(text),
        "voiesRecours": extract_voies_recours(text),
    }
