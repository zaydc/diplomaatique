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
    Extrait la phrase introductive "Sur proposition/avis/rapport ...".

    Tolérant au bruit OCR : "Sur" peut être collé au caractère précédent
    (ex: ";Sur proposition") ou traverser un saut de ligne. On borne la
    capture au verbe d'action suivant pour éviter d'avaler l'ARRÊTE.
    """
    pattern = re.compile(
        r"(?:^|(?<=[;.\n]))\s*Sur\s+(?:la\s+|le\s+|l[’']\s*)?(proposition|avis|rapport)(.*?)"
        r"(?=\b(?:ARR[ÊE]TE|D[ÉE]CIDE|ORDONNE|AUTORISE|CONSTATE|NOMME|APPROUVE)\b|\n\s*\n|$)",
        re.IGNORECASE | re.DOTALL,
    )
    m = pattern.search(text)
    if not m:
        return None
    content = (m.group(1) + m.group(2)).strip()
    content = re.split(r"(?i)\bARR[ÊE]TE\b|\bD[ÉE]CIDE\b", content)[0]
    # Coupe à la fin de la phrase (premier ; ou . suivi d'une majuscule ou fin)
    content = re.split(r";|\n", content)[0].strip()
    return content.rstrip(" :;,")
 
 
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
 
    Sépare chaque occurrence de "Considérant" en un bloc distinct,
    en gérant les collages OCR et les retours à la ligne.
    """
    considerants: List[str] = []
 
    # Normalisation : séparer les "Considérant" collés au texte précédent
    text = re.sub(r"([.;:!])(\s*Consid[eéèê]rant)", r"\1\n\2", text, flags=re.IGNORECASE)
 
    # Découper le texte sur chaque occurrence de "Considérant"
    parts = re.split(r"(Consid[eéèê]rant)", text, flags=re.IGNORECASE)
 
    # parts = [avant, "Considérant", suite1, "Considérant", suite2, ...]
    # On parcourt par paires (mot-clé + suite)
    for i in range(1, len(parts), 2):
        if i + 1 >= len(parts):
            break
        bloc = parts[i + 1]
 
        # Couper à la fin du considérant : avant "Sur ", "ARRÊTE", "Article 1"
        bloc = re.split(r"(?i)\bSur\s+proposition\b|\bARR[ÊE]TE\b|\bArticle\s+(?:1er|1)\b", bloc)[0]
 
        considerant_text = re.sub(r"\s+", " ", bloc).strip().rstrip(";:.,| ")
 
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
    # Gère les deux ordres : "Voies et délais de recours" et "Délais et voies de recours"
    recours_stop = re.compile(
        r"voies?\s+(?:et\s+)?d[ée]lais?\s+de\s+recours"
        r"|d[ée]lais?\s+et\s+voies?\s+de\s+recours"
        r"|recours\s+(?:gracieux|hi[ée]rarchique|contentieux)",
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
    Capture les phrases complètes pour chaque type de recours en gérant
    les artefacts OCR courants (phrases collées, caractère '|', etc.).
    """
    voies: List[Dict[str, str]] = []
 
    # Chercher le titre "Voies et délais de recours" / "Délais et voies de recours"
    section_start = re.search(
        r"voies?\s+(?:et\s+)?d[ée]lais?\s+de\s+recours|d[ée]lais?\s+et\s+voies?\s+de\s+recours",
        text, re.IGNORECASE,
    )
    if section_start:
        bloc = text[section_start.start():]
    else:
        first_recours = re.search(
            r"recours\s+(?:gracieux|hi[ée]rarchique|contentieux)",
            text, re.IGNORECASE,
        )
        if not first_recours:
            return voies
        start_pos = max(0, first_recours.start() - 300)
        bloc = text[start_pos:]
 
    # Normaliser les artefacts OCR
    bloc_clean = re.sub(r"\s+", " ", bloc).strip()
    bloc_clean = re.sub(r"\s*\|\s*", " ", bloc_clean)  # Supprimer les '|' OCR
    # Ajouter un espace après '.' suivi d'une majuscule (phrases collées type "rejet.Le")
    bloc_clean = re.sub(r"\.(?=[A-ZÀÂÄÉÈÊËÏÎÔÖÙÛÜÇ])", ". ", bloc_clean)
 
    # Stratégie 1 : patterns ancrés sur le début de phrase (format standard)
    # Les '.' internes (ex: "ministre.chargé") sont gérés via re.DOTALL sur .{0,N}?
    full_patterns = [
        (
            r"le\s+pr[ée]sent\s+arr[êe]t[ée]\b.{0,60}?recours\s+gracieux"
            r".{0,500}?(?:rejet\s*\.|d[ée]cision\s+implicite\b[^.]*\.)",
            "gracieux",
        ),
        (
            r"le\s+pr[ée]sent\s+arr[êe]t[ée]\b.{0,80}?recours\s+hi[ée]rarchique"
            r".{0,600}?(?:rejet\s*\.|d[ée]cision\s+implicite\b[^.]*\.)",
            "hiérarchique",
        ),
        (
            r"un\s+recours\s+contentieux\b.{0,500}?\.",
            "contentieux",
        ),
    ]
 
    for pattern, _name in full_patterns:
        m = re.search(pattern, bloc_clean, re.IGNORECASE | re.DOTALL)
        if m:
            content = re.sub(r"\s+", " ", m.group(0)).strip().rstrip(";.,")
            if len(content) > 10:
                voies.append({"voieRecours": content})
 
    if voies:
        return voies
 
    # Fallback : format liste ("soit un recours gracieux, ..." ou pas de formule standard)
    for kw_pattern in [
        r"recours\s+gracieux",
        r"recours\s+hi[ée]rarchique",
        r"recours\s+contentieux",
    ]:
        m = re.search(kw_pattern, bloc_clean, re.IGNORECASE)
        if not m:
            continue
        pre = bloc_clean[: m.start()]
        last_bound = max(pre.rfind(". "), pre.rfind("; "), pre.rfind("- "))
        sent_start = last_bound + 2 if last_bound != -1 else 0
        post = bloc_clean[m.start():]
        period_m = re.search(r"\.\s", post)
        sent_end_rel = period_m.end() if period_m else len(post)
        sent_end = m.start() + sent_end_rel
        content = bloc_clean[sent_start:sent_end].strip().rstrip(";.,")
        if len(content) > 10:
            voies.append({"voieRecours": content})
 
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