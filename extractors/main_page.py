import re

from typing import List, Dict, Optional, Any

def _header_block(text: str) -> str:

    """

    Essaie de recuperer uniquement le bloc d'entete de l'arrete.



    Dans ce bloc on trouve generalement les services, directions, etc. avant les "Vu", "Sur" et le dispositif.

    On s'arrete des qu'on voit une ligne qui commence par un mot-cle (Vu, Sur, Article...).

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

    et de renvoyer une version "standardisee" (par ex. toujours "arrete").

    """

    # Pré-check : première ligne non vide (titre du document)
    first_lines = [l.strip() for l in text.splitlines() if l.strip()]
    if first_lines:
        first = first_lines[0].lower()
        if re.match(r"arr[êe]t", first):
            return "arrêté"
        if re.match(r"d[ée]cision", first):
            return "décision"
        if re.match(r"d[ée]lib[ée]ration", first):
            return "délibération"

    # On cherche d'abord dans les zones les plus significatives :
    # le titre / l'entête, puis le verbe de dispositif, puis seulement le reste.
    header = _header_block(text)

    header_lines = [line.strip() for line in text.splitlines() if line.strip()]
    title_zone = "\n".join(header_lines[:12])

    dispositif_match = re.search(
        r"^\s*(D[ÉE]CIDE|ARR[ÊE]TE|D[ÉE]LIB[ÉE]RE)\b",
        text,
        re.IGNORECASE | re.MULTILINE,
    )
    dispositif_zone = dispositif_match.group(1) if dispositif_match else ""

    # dispositif_zone en premier : le verbe de dispositif est le signal le plus fiable
    zones = [dispositif_zone, title_zone, header, text]

    type_patterns = [
        # "décision" seulement si isolé en tête de ligne ou précédé de "n°" (évite les "décisions de rejet")
        ("décision", [r"^\s*d[ée]cision\b", r"\bd[ée]cision\s+n[°ºo]", r"^\s*d[ée]cide\b"]),
        ("arrêté", [r"\barr[êe]t[ée]\s+pr[ée]fectoral\b", r"\barr[êe]t[ée]\b", r"^\s*arr[êe]te\b"]),
        ("délibération", [r"\bd[ée]lib[ée]ration\b", r"^\s*d[ée]lib[ée]re\b"]),
    ]

    for zone in zones:
        found_types = []

        for normalized_type, patterns in type_patterns:
            if any(re.search(pattern, zone, re.IGNORECASE | re.MULTILINE) for pattern in patterns):
                found_types.append(normalized_type)

        if not found_types:
            continue

        for prioritized_type in ("décision", "arrêté", "délibération"):
            if prioritized_type in found_types:
                return prioritized_type

    return None





def extract_date_arrete(text: str) -> Optional[str]:

    """

    Extrait la date de l'arrete au format ISO AAAA-MM-JJ.



    On essaie plusieurs patterns classiques comme :

    - "Fait à [ville] le 02 avril 2025"

    - "02/04/2025"

    - "le 2 avril 2025"

    """

    mois_map = {
        "janvier": "01", "janv": "01",
        "février": "02", "fevrier": "02", "févr": "02", "fevr": "02",
        "mars": "03",
        "avril": "04", "avr": "04",
        "mai": "05",
        "juin": "06",
        "juillet": "07", "juil": "07",
        "août": "08", "aout": "08",
        "septembre": "09", "sept": "09",
        "octobre": "10", "oct": "10",
        "novembre": "11", "nov": "11",
        "décembre": "12", "decembre": "12", "déc": "12", "dec": "12",
    }

    def _parse(jour: str, mois: str, annee: str) -> Optional[str]:
        """Valide et formate une date extraite. Retourne None si invalide."""
        an = int(annee)
        if not (2000 <= an <= 2030):
            return None
        mois_num = mois_map.get(mois.lower())
        if mois_num is None:
            # mois numérique (ex: "04") — accepté seulement s'il est entre 01 et 12
            if mois.isdigit() and 1 <= int(mois) <= 12:
                mois_num = mois.zfill(2)
            else:
                return None
        j = int(jour)
        if not (1 <= j <= 31):
            return None
        return f"{an}-{mois_num}-{jour.zfill(2)}"

    # On cherche la date uniquement dans le bloc de signature (après le verbe juridique),
    # pour éviter de capturer des dates présentes dans les visas ("Vu l'arrêté du 3 mars...").
    verb_match = re.search(r"\b(?:arr[êe]te|d[ée]cide|ordonne|autorise)\b", text, re.IGNORECASE)
    search_zone = text[verb_match.start():] if verb_match else text

    # Regex commune pour une date : jour + mois (lettres ou abréviation avec point optionnel) + année
    _DATE_RE = r"(\d{1,2})\s+(\w+)\.?\s+(\d{4})"

    # Pattern 1 : "Fait à [ville], le 02 avril 2025"
    m = re.search(rf"Fait\s+[àa]\s+[^,\n]+,?\s+le\s+{_DATE_RE}", search_zone, re.IGNORECASE)
    if m:
        result = _parse(*m.groups())
        if result:
            return result

    # Pattern 2 : "[Ville], le 02 avril 2025" (sans "Fait à", format signature)
    m = re.search(rf"[A-ZÀ-Ö][^,\n]{{3,40}},\s+le\s+{_DATE_RE}", search_zone, re.IGNORECASE)
    if m:
        result = _parse(*m.groups())
        if result:
            return result

    # Pattern 3 : "le 02 avril 2025" isolé dans la zone de signature
    for m in re.finditer(rf"\ble\s+{_DATE_RE}", search_zone, re.IGNORECASE):
        result = _parse(*m.groups())
        if result:
            return result

    # Pattern 4 : "02/04/2025" (format numérique)
    m = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", search_zone)
    if m:
        result = _parse(m.group(1), m.group(2), m.group(3))
        if result:
            return result

    # Pattern 5 (fallback) : chercher dans les 600 derniers caractères (zone signature)
    tail = text[-600:]
    for m in re.finditer(rf"\b(?:du|le)\s+{_DATE_RE}", tail, re.IGNORECASE):
        result = _parse(*m.groups())
        if result:
            return result

    return None





def extract_auteur(text: str) -> Optional[str]:

    """

    Extrait l'auteur de l'arrete (prefet, sous-prefet, directeur, maire...).



    On limite la recherche a l'entete du document pour eviter de recuperer des

    occurrences parasite dans le corps des articles.

    """

    # Patterns plus larges pour attraper differents profils d'auteurs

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



    # On limite la recherche au bloc avant le premier "Vu" ou "Considérant"
    # pour éviter de capturer du texte dans les visas ou le dispositif.
    stop = re.search(r"^\s*(?:Vu\b|Consid[eéèê]rant\b)", text, re.IGNORECASE | re.MULTILINE)
    header = text[: stop.start()] if stop else text[:2000]

    for pattern in auteur_patterns:

        match = re.search(pattern, header, re.IGNORECASE)

        if match:

            return match.group(1).strip()



    return None





def extract_service(text: str) -> List[Dict[str, str]]:

    """

    Extrait les services ou bureaux cites dans l'entete de l'arrete.



    On repere des mots comme "Direction", "Bureau", "Service", "Secrétariat" etc.

    et on les range dans des petits dictionnaires pour rester coherents avec le schema JSON.

    """

    services: List[Dict[str, str]] = []



    # On se limite au bloc d'entete, qui est cense contenir la liste des services

    header = _header_block(text)



    # Patterns pour differents types de services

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

            # Tronquer aux séparateurs " - " (ex: "Direction ... - 08-2025-03-31-00001 - Titre")
            service_name = re.split(r"\s+-\s+", service_name)[0].strip()

            # Tronquer aux indicateurs d'adresse (code postal 5 chiffres, numéro de rue)
            service_name = re.split(r"\d{5}", service_name)[0].strip()
            service_name = re.split(r"\d{2,}(?=\s+(?:avenue|rue|chemin|boulevard|impasse|route|allée))", service_name, flags=re.IGNORECASE)[0].strip()

            # Tronquer aux symboles parasites (©, @, •)
            service_name = re.split(r"[©@•]", service_name)[0].strip()

            # Supprimer la ponctuation finale parasite
            service_name = service_name.rstrip(" -|/\\")

            # On filtre les morceaux trop courts, trop longs ou visiblement bruités

            if len(service_name) < 6:

                continue

            if len(service_name) > 150:

                continue

            if re.search(r"\b(article|arr[êe]te|vu|consid[ée]rant)\b", service_name, re.IGNORECASE):

                continue

            # Filtre : contient un numéro d'acte (ex: 08-2025-03-31-00001)
            if re.search(r"\b(?:\d{1,3}|2[AB])-\d{4}-\d{2}-\d{2}-\d{5}\b", service_name):

                continue

            # Determiner la "categorie" du service (bureau, direction, service...)

            if "bureau" in service_name.lower():

                services.append({"bureau": service_name})

            elif "direction" in service_name.lower():

                services.append({"direction": service_name})

            elif "service" in service_name.lower():

                services.append({"service": service_name})

            elif "secrétariat" in service_name.lower():

                services.append({"bureau": service_name})



    # On retire les doublons tout en conservant l'ordre

    unique_services: List[Dict[str, str]] = []

    seen = set()

    for service in services:

        service_key = list(service.values())[0]

        if service_key not in seen:

            unique_services.append(service)

            seen.add(service_key)



    return unique_services





def extract_signataire(text: str) -> Optional[str]:
    """
    Extrait le signataire de l'arrêté (la personne qui signe).

    Le signataire se trouve en fin de document. On limite la recherche
    à la zone signature (derniers 1500 caractères) et on cherche un
    pattern "Prénom NOM" où le nom est en majuscules.
    """
    zone = text[-1500:] if len(text) > 1500 else text

    noise = re.compile(
        r"\b(article|chevalier|officier|commandeur|pr[ée]fecture|"
        r"minist[èe]re|direction|bureau|maire|charg[ée]s?|"
        r"arr[êe]t[ée]|d[ée]cret|ordonnance|code|vu|"
        r"pr[ée]fet|pr[ée]f[èe]te|directeur|directrice|"
        r"cabinet|service|longueur|free|raymond\s+iv|"
        r"finist[èe]re|sart[èe]ne|monsieur|madame|mme|mlle)\b",
        re.IGNORECASE,
    )
    address_num = re.compile(r"\d|@|\.fr\b|\bcedex\b", re.IGNORECASE)

    def is_valid(cand: str) -> bool:
        if not cand or len(cand) < 8 or len(cand) > 60:
            return False
        if "\n" in cand:
            return False
        if noise.search(cand):
            return False
        if address_num.search(cand):
            return False
        words = cand.split()
        if len(words) < 2:
            return False
        last_word = words[-1]
        if len(last_word) < 3 or not last_word.isupper():
            return False
        first = words[0]
        if not re.search(r"[a-zà-ÿ]{2,}", first):
            return False
        return True

    name_pattern = re.compile(
        r"([A-ZÀÂÄÉÈÊËÏÎÔÖÙÛÜÇ][a-zà-öø-ÿ'\-\ufffd]{2,}"
        r"(?:[\s\-][A-ZÀÂÄÉÈÊËÏÎÔÖÙÛÜÇ][a-zà-öø-ÿ'\-\ufffd]+)?"
        r"\s+[A-ZÀÂÄÉÈÊËÏÎÔÖÙÛÜÇ][A-ZÀÂÄÉÈÊËÏÎÔÖÙÛÜÇ\-]{2,}"
        r"(?:[\s\-][A-ZÀÂÄÉÈÊËÏÎÔÖÙÛÜÇ][A-ZÀÂÄÉÈÊËÏÎÔÖÙÛÜÇ\-]{1,}){0,2})"
    )

    signed = re.search(r"\bSIGN[ÉE]?\s+" + name_pattern.pattern, zone)
    if signed and is_valid(signed.group(1)):
        return signed.group(1).strip()

    delegation = re.search(
        r"Pour\s+le\s+pr[ée]f[eè]t\s+et\s+par\s+d[ée]l[ée]gation.{0,200}?" + name_pattern.pattern,
        zone,
        re.IGNORECASE | re.DOTALL,
    )
    if delegation and is_valid(delegation.group(1)):
        return delegation.group(1).strip()

    last = None
    for m in name_pattern.finditer(zone):
        cand = m.group(1).strip()
        if is_valid(cand):
            last = cand
    return last





def extract_lieu(text: str) -> Optional[str]:
    """
    Extrait le lieu de signature de l'arrêté (en général une ville).

    Cherche les patterns :
        "Fait à Ville"
        "Ville, le JJ mois AAAA"
    Filtre le bruit OCR et les candidats aberrants.
    """
    zone = text

    noise = re.compile(
        r"\b(pr[ée]fet|pr[ée]fecture|direction|cabinet|service|"
        r"libert[ée]|[ée]galit[ée]|fraternit[ée]|minist[èe]re|"
        r"arr[êe]t[ée]|article|vu|consid[ée]rant)\b",
        re.IGNORECASE,
    )

    def clean(cand: str) -> Optional[str]:
        cand = cand.strip(" \t,;:.-")
        if not cand or len(cand) < 2 or len(cand) > 40:
            return None
        if "\n" in cand or noise.search(cand):
            return None
        if not re.search(r"[A-Za-zÀ-ÿ]", cand):
            return None
        return cand

    # Pattern "Fait à Ville" : capture jusqu'au saut de ligne, virgule, ou ", le JJ"
    fait_a = re.search(
        r"Fait\s+(?:à|a)\s+([A-ZÀÂÄÉÈÊËÏÎÔÖÙÛÜÇ][A-Za-zÀ-ÿ'\-\s\ufffd]{1,38}?)(?=[,\n]|\s+le\s+\d)",
        zone,
    )
    if fait_a:
        c = clean(fait_a.group(1))
        if c:
            return c

    # Pattern "Ville, le JJ mois AAAA" : on prend le dernier match (plus proche de la fin)
    ville_date = re.findall(
        r"(?:^|\n)[^\n]*?([A-ZÀÂÄÉÈÊËÏÎÔÖÙÛÜÇ][A-Za-zÀ-ÿ'\-\ufffd]+(?:[\s\-][A-Za-zÀ-ÿ'\-\ufffd]+){0,4})\s*,\s*le\s+\d{1,2}",
        zone,
    )
    for raw in reversed(ville_date):
        c = clean(raw)
        if c:
            return c

    return None

def extract_annexes(text: str) -> list:
    """
    Extrait les annexes d'un texte d'arrêté.
    Détecte les séparateurs de type 'ANNEXE' ou 'A N N E X E' isolés sur une ligne.
    """
    annexes = []
    
    # Recherche du mot clé "ANNEXE" en début de ligne (avec tolérance pour l'espacement OCR)
    # Capture également ce qui suit sur la même ligne (ex: " 1", " au présent arrêté", etc.)
    pattern = re.compile(r'^\s*(A\s*N\s*N\s*E\s*X\s*E\s*S?|ANNEXES?)\b(.*)$', re.MULTILINE | re.IGNORECASE)
    
    matches = list(pattern.finditer(text))
    
    if not matches:
        return annexes
        
    for i, match in enumerate(matches):
        # L'index où commence le contenu de l'annexe (juste après la ligne de titre)
        start_idx = match.end()
        
        # On construit le titre de l'annexe (ex: "Annexe 1", "Annexe à l'arrêté...")
        suffix = match.group(2).strip()
        titre = "Annexe" + (f" {suffix}" if suffix else "")
        
        # La fin est soit le début de l'annexe suivante, soit la fin totale du texte de l'acte
        end_idx = matches[i+1].start() if i + 1 < len(matches) else len(text)
        
        contenu = text[start_idx:end_idx].strip()
        
        # On ajoute l'annexe uniquement si elle contient un minimum de texte (évite les faux positifs)
        if len(contenu) > 15:
            annexes.append({
                "titre": titre,
                "contenu": contenu
            })
            
    return annexes


def extract_logos(text: str) -> List[Dict]:
    """
    Extrait les logos préfectoraux (PREFET DE/DU/DES xxx + devises républicaines).

    Produit une liste d'objets de la forme :
      [{"logo": {"texte": "PREFET DE L'ALLIER Liberté Egalité Fraternité", "url": null}}]

    Gère les cas fréquents dans les PDF (texte OCR concaténé sans espaces) :
      "EsPREFETDE L'ALLIERLibertéEgalitéFraternité"
      "ExPREFETDU HAUT-RHINLibertéEgalitéFraternité"
      "PREFETDES HAUTS-DE-SEINELibertéEgalitéFraternité"
      "enPREFETEDE L'AISNELibertéÉgalitéFraternité"
    """
    logos: List[Dict] = []
    seen: set = set()

    # Composantes du logo préfectoral
    _PREFET  = r"PR[EÉ]F[EÉ]T[EÉ]?"
    _ARTICLE = r"(?:DE\s+L[''']|DU\s+|DES\s+|DE\s+LA\s+|DE\s+LES?\s+|DE\s+)"
    # Nom de département : majuscules + tiret + apostrophe uniquement (pas d'espace,
    # pour éviter d'absorber du texte intercalé par l'OCR)
    _DEPT    = r"([A-ZÀÂÄÉÈÊËÎÏÔÙÛÜÆŒÇ][A-ZÀÂÄÉÈÊËÎÏÔÙÛÜÆŒÇ'-]+?)"
    _DEVISES = r"(Libert[eéÉ]\s*[+•·]?\s*[EÉ]galit[eéÉ]\s*[+•·]?\s*Fraternit[eéÉ])"

    logo_re = re.compile(
        rf"({_PREFET})"    # groupe 1 : PREFET / PREFETE / PRÉFET / PRÉFÈTE
        rf"\s*[|]?\s*"     # séparateur optionnel (artifact OCR : pipe, espace)
        rf"({_ARTICLE})"   # groupe 2 : DE L' / DU / DES / DE LA / …
        rf"{_DEPT}"        # groupe 3 : nom du département (lazy)
        rf"\s*"            # espace ou saut de ligne optionnel
        rf"{_DEVISES}",    # groupe 4 : Liberté Egalité Fraternité
        re.IGNORECASE,
    )

    for m in logo_re.finditer(text):
        prefet      = m.group(1).strip().upper()
        article     = m.group(2).strip()
        dept        = m.group(3).strip()
        devises_raw = m.group(4).strip()

        # Normaliser les devises : supprimer les séparateurs +/•, ajouter des espaces
        devises = re.sub(
            r"(Libert[eéÉ])\s*[+•·]?\s*([EÉ]galit[eéÉ])\s*[+•·]?\s*(Fraternit[eéÉ])",
            r"\1 \2 \3",
            devises_raw,
            flags=re.IGNORECASE,
        )

        # Reconstruction : pas d'espace si l'article se termine par une apostrophe
        if article.endswith(("'", "\u2019", "\u2018")):
            combined_dept = f"{article}{dept}"   # "DE L'ALLIER"
        else:
            combined_dept = f"{article} {dept}"  # "DU DOUBS" / "DES HAUTS-DE-SEINE"

        texte = f"{prefet} {combined_dept} {devises}"

        # Déduplication (insensible à la casse)
        key = re.sub(r"\s+", " ", texte).lower()
        if key not in seen:
            seen.add(key)
            logos.append({"logo": {"texte": texte, "url": None}})

    return logos


def extract_details(text: str, prefecture_id: Optional[str] = None, prefecture_name: Optional[str] = None) -> Dict[str, Any]:

    """

    Regroupe tous les details administratifs extraits d'un arrete.



    Cela permet d'avoir en une seule structure :

    - le type d'acte,

    - la date,

    - l'auteur et le signataire,

    - les services mentionnes,

    - le lieu de signature.

    """

    return {

        "type": extract_type(text),

        "dateArrete": extract_date_arrete(text),

        "auteur": extract_auteur(text),

        "service": extract_service(text),

        "signataire": extract_signataire(text),

        "lieu": extract_lieu(text),

        "logos": extract_logos(text),

    }
