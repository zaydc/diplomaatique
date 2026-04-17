from pathlib import Path
import json
import argparse
import re
 
from extractors.metadata import extract_metadata
from extractors.summary import extract_summary
from extractors.title_page import extract_title_pages
from extractors.visas_articles import extract_content
from extractors.main_page import extract_details, extract_annexes
from extractors.actes import extract_actes
 
# Mapping code département -> article contracté pour générer "préfecture de/du/de la/de l'"
_PREFECTURE_ARTICLES = {
    "01": "de l'", "02": "de l'", "03": "de l'",
    "04": "des ", "05": "des ",
    "06": "des ",
    "07": "de l'",
    "08": "des ",
    "09": "de l'",
    "10": "de l'",
    "11": "de l'",
    "12": "de l'",
    "13": "des ",
    "14": "du ",
    "15": "du ",
    "16": "de la ",
    "17": "de la ",
    "18": "du ",
    "19": "de la ",
    "2A": "de la ",
    "2B": "de la ",
    "21": "de la ",
    "22": "des ",
    "23": "de la ",
    "24": "de la ",
    "25": "du ",
    "26": "de la ",
    "27": "de l'",
    "28": "de l'",
    "29": "du ",
    "30": "du ",
    "31": "de la ",
    "32": "du ",
    "33": "de la ",
    "34": "de l'",
    "35": "de l'",
    "36": "de l'",
    "37": "de l'",
    "38": "de l'",
    "39": "du ",
    "40": "des ",
    "41": "du ",
    "42": "de la ",
    "43": "de la ",
    "44": "de la ",
    "45": "du ",
    "46": "du ",
    "47": "du ",
    "48": "de la ",
    "49": "du ",
    "50": "de la ",
    "51": "de la ",
    "52": "de la ",
    "53": "de la ",
    "54": "de ",
    "55": "de la ",
    "56": "du ",
    "57": "de la ",
    "58": "de la ",
    "59": "du ",
    "60": "de l'",
    "61": "de l'",
    "62": "du ",
    "63": "du ",
    "64": "des ",
    "65": "des ",
    "66": "des ",
    "67": "du ",
    "68": "du ",
    "69": "du ",
    "70": "de la ",
    "71": "de ",
    "72": "de la ",
    "73": "de la ",
    "74": "de la ",
    "75": "de ",
    "76": "de la ",
    "77": "de ",
    "78": "des ",
    "79": "des ",
    "80": "de la ",
    "81": "du ",
    "82": "de ",
    "83": "du ",
    "84": "de ",
    "85": "de la ",
    "86": "de la ",
    "87": "de la ",
    "88": "des ",
    "89": "de l'",
    "90": "du ",
    "91": "de l'",
    "92": "des ",
    "93": "de la ",
    "94": "du ",
    "95": "du ",
}
 
 
def _titre_depuis_corps(text: str):
    """
    Fallback pour récupérer un titre depuis les 15 premières lignes du texte.
    Retourne la première ligne qui est soit en majuscules, soit commence par
    "arrêté" ou "décision" (insensible à la casse).
    """
    if not text:
        return None
    lignes = [l.strip() for l in text.splitlines() if l.strip()]
    for ligne in lignes[:15]:
        if ligne.isupper():
            return ligne
        low = ligne.lower()
        if low.startswith("arrêté") or low.startswith("arrete") or low.startswith("décision") or low.startswith("decision"):
            return ligne
    return None
 
 
def diplomaatique(base_id: str, text: str, attrap_metadata: dict, out_dir_name: str) -> None:
    """
    Fonction principale du projet d'extraction.
 
    Paramètres :
    - base_id : identifiant de base du RAA (nom du fichier txt sans extension)
    - text : texte complet OCRisé
    - attrap_metadata : métadonnées extraites par ATTRAP
    - out_dir_name : nom du répertoire de sortie
 
    Objectif : reconstruire pour chaque arrêté du recueil
    un JSON structuré avec métadonnées et contenu juridique.
    """
 
    # Extraction des métadonnées globales du recueil (préfecture, numéro RAA, date...)
    meta = extract_metadata(text, attrap_metadata)
 
    # Sommaire : pour chaque numéro d'acte : titre, nb pages, page début, etc.
    summaries = {d["numero"]: d for d in extract_summary(text)}
    summary_nums = list(summaries.keys())
 
    # Pages de titre : titres d'arrêtés non détectés dans le sommaire
    title_pages = {d["numero"]: d for d in extract_title_pages(text)}
 
    # Extraction des actes : blocs de texte correspondant à chaque arrêté
    actes = extract_actes(text)
 
    # Filtrage des actes pour ne garder que ceux qui contiennent des mots-clés juridiques
    actes = [
    a for a in actes
    if re.search(r"\b(Vu|Consid[ée]rant|ARR[ÊE]TE)\b", a, re.IGNORECASE)
    ]
 
    # Création du répertoire de sortie s'il n'existe pas
    out_dir = Path(out_dir_name)
 
    # Génération d'un JSON par numéro d'arrêté détecté
    for idx, bloc_texte in enumerate(actes, start=1):
        
        # Correspondance entre l'ordre d'extraction des actes et les numéros du sommaire
        numero = summary_nums[idx-1] if idx-1 < len(summary_nums) else None
        # Récupération infos sommaire et pages de titre
        sum_entry = summaries.get(numero)
        title_entry = title_pages.get(numero)
 
        # Extraction du contenu juridique (visas, articles, etc.)
        content_data = extract_content(bloc_texte)
 
        # Extraction des détails administratifs (type, auteur, signataire, lieu...)
        details_data = extract_details(bloc_texte, meta.get("prefecture_id"), meta.get("prefecture_name"))
 
        # Champs calculés depuis le sommaire : dernière page, etc.
        pagefin = None
        if sum_entry and sum_entry.get("nb_pages") and sum_entry.get("page_debut"):
            pagefin = sum_entry["page_debut"] + sum_entry["nb_pages"] - 1
 
        # Génération du texte d'origine du RAA basé sur la préfecture
        origineRAA = None
        if meta.get("prefecture_name"):
            name = meta["prefecture_name"]
            article = _PREFECTURE_ARTICLES.get(str(meta.get("prefecture_id", "")), "du ")
            origineRAA = f"recueil des actes administratifs de la préfecture {article}{name}"
 
        # Champs extraits réutilisés
        visas = content_data.get("visas", [])
        service = details_data.get("service", [])
        articles = content_data.get("dispositif", {}).get("articles", [])
 
        # Structure finale aplatie pour un arrêté
        doc_flat = {
            "id": f"{base_id}-{idx:02d}",
            "titre": (sum_entry.get("titre") if sum_entry else None) or (title_entry.get("titre") if title_entry else None) or _titre_depuis_corps(bloc_texte) or "",
            "numero": sum_entry.get("numero") if sum_entry else (numero or ""),
            "source": meta.get("source_pdf") or "",
            "numeroPrefecture": f"préfecture n°{meta.get("prefecture_id", "")}",
            "numeroRAA": meta.get("numero_raa") or "",
            "dateRAA": meta.get("date_publication") or "",
            "origineRAA": origineRAA or "",
            "pageDebut": sum_entry.get("page_debut") if sum_entry else None,
            "pageFin": pagefin,
            "nombrePages": sum_entry.get("nb_pages") if sum_entry else None,
            "type": details_data.get("type") or "",
            "considerant": content_data.get("considerant", []),
            "annexes": extract_annexes(bloc_texte),
            "autre": [],
            "voiesRecours": content_data.get("voiesRecours", []),
        }
 
        # Champs optionnels de type string — inclus seulement si non None/vides
        # (le schéma déclare "type": "string" sans null pour ces champs)
        _optional_strings = {
            "dateArrete": details_data.get("dateArrete"),
            "auteur":     details_data.get("auteur"),
            "signataire": details_data.get("signataire"),
            "lieu":       details_data.get("lieu"),
            "sur":        content_data.get("sur"),
            "verbe":      content_data.get("verbe"),
        }
        for _k, _v in _optional_strings.items():
            if _v is not None:
                doc_flat[_k] = _v
 
        # Champs optionnels avec minItems:1 — inclus seulement si non vides
        logos = details_data.get("logos", [])
        if logos:
            doc_flat["logos"] = logos
        if visas:
            doc_flat["visas"] = visas
        if service:
            doc_flat["service"] = service
        if articles:
            doc_flat["dispositif"] = {"articles": articles}
 
        # Nettoyage des valeurs "None" string produites par certains extracteurs
        doc_flat = {k: (None if v == "None" else v) for k, v in doc_flat.items()}
        # Supprimer les champs optionnels string qui seraient devenus None après nettoyage
        _opt_keys = set(_optional_strings.keys())
        doc_flat = {k: v for k, v in doc_flat.items() if not (k in _opt_keys and v is None)}
 
        # Réordonnancement des clés selon l'ordre canonique du schéma
        _KEY_ORDER = [
            "id", "titre", "numero", "source", "numeroPrefecture", "numeroRAA", "dateRAA", "origineRAA",
            "pageDebut", "pageFin", "nombrePages", "type",
            "dateArrete", "auteur", "service", "signataire", "lieu",
            "visas", "sur", "verbe", "considerant", "dispositif",
            "annexes", "autre", "logos", "voiesRecours",
        ]
        doc_flat = {k: doc_flat[k] for k in _KEY_ORDER if k in doc_flat}
 
        # Écriture du JSON de l'arrêté dans le répertoire de sortie
        file_name = f"{base_id}-{idx:02d}.json"
        out_path = out_dir / file_name
        with out_path.open("w", encoding="utf-8") as fp:
            json.dump(doc_flat, fp, ensure_ascii=False, indent=2)
 
        print(f"done {out_path}")
 
def parse_raa(text):
 
    actes = extract_actes(text)
 
    results = []
 
    for acte in actes:
 
        content = extract_content(acte)
 
        results.append(content)
 
    return results
 
def cli() -> None:
    """
    Interface CLI pour lancer le script depuis le terminal.
 
    Exemple d'utilisation :
        python diplomaatique.py mon_raa.txt metadata.json --output output
 
    Lit le fichier texte du RAA + JSON métadonnées,
    puis appelle la fonction `diplomaatique` pour générer les fichiers JSON.
    """
    p = argparse.ArgumentParser(
        description="Extraction des actes d'un RAA et creation d'un fichier JSON par arrete"
    )
    p.add_argument("raa_txt", help="fichier texte du RAA (deja extrait depuis le PDF via OCR)")
    p.add_argument("metadata", help="fichier JSON avec les metadonnees associees au RAA")
    p.add_argument("--output", help="repertoire de sortie pour les JSON generes", nargs="?")
    args = p.parse_args()
 
    # Si l'utilisateur ne précise pas de dossier de sortie : valeur par défaut
    output = args.output if args.output else "output"
    out_dir = Path(output)
    out_dir.mkdir(parents=True, exist_ok=True)
 
    # Lecture du texte et métadonnées puis lancement du traitement
    base_id = Path(args.raa_txt).stem
    text = Path(args.raa_txt).read_text(encoding="utf-8", errors="replace")
    with open(Path(args.metadata)) as json_file:
        metadata = json.load(json_file)
    diplomaatique(base_id, text, metadata, output)
 
 
cli()