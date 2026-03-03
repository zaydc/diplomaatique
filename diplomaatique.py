from pathlib import Path
import json
import argparse
import re

from extractors.metadata import extract_metadata
from extractors.summary import extract_summary
from extractors.title_page import extract_title_pages
from extractors.visas_articles import extract_content
from extractors.main_page import extract_details
from extractors.main_page import extract_details, extract_annexes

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

    # Pages de titre : titres d'arrêtés non détectés dans le sommaire
    title_pages = {d["numero"]: d for d in extract_title_pages(text)}

    # Construction de la liste ordonnée des numéros d'arrêtés
    # depuis le sommaire + ajouts des pages de titre uniquement
    ordered_nums = list(summaries) + [n for n in title_pages if n not in summaries]

    # --- DÉCOUPAGE DU TEXTE EN BLOCS PAR ARRÊTÉ ---
    # Repérage des positions de chaque numéro dans le texte global,
    # puis découpage en "tranches" consécutives.
    act_positions = []
    for num in ordered_nums:
        # Recherche de toutes les occurrences du numéro dans le texte global
        matches = list(re.finditer(re.escape(num), text))
        if matches:
            # 1ère occurrence : généralement dans le sommaire
            # 2ème occurrence : début de l'acte dans le corps du document
            idx_start = matches[1].start() if len(matches) > 1 else matches[0].start()
            act_positions.append((idx_start, num))

    # Tri des arrêtés selon ordre d'apparition réel dans le fichier
    act_positions.sort(key=lambda x: x[0])

    # Construction du dictionnaire de blocs : { "numéro_arrêté": "texte de l'arrêté" }
    blocks = {}
    for i in range(len(act_positions)):
        start = act_positions[i][0]
        end = act_positions[i + 1][0] if i + 1 < len(act_positions) else len(text)
        num = act_positions[i][1]
        blocks[num] = text[start:end]

    out_dir = Path(out_dir_name)

    # Génération d'un JSON par numéro d'arrêté détecté
    for idx, numero in enumerate(ordered_nums, start=1):
        # Récupération infos sommaire et pages de titre
        sum_entry = summaries.get(numero)
        title_entry = title_pages.get(numero)

        # Texte brut correspondant à cet arrêté uniquement
        bloc_texte = blocks.get(numero, "")
        if not bloc_texte:
            # En cas de problème regex : dégradation vers texte complet
            bloc_texte = text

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
            origineRAA = f"recueil des actes administratifs de la préfecture du {meta['prefecture_name']}"

        # Structure finale aplatie pour un arrêté
        doc_flat = {
            "id": f"{base_id}-{idx:02d}",
            "titre": sum_entry.get("titre") if sum_entry else (title_entry.get("titre") if title_entry else None),
            "numero": sum_entry.get("numero") if sum_entry else numero,
            "source": meta.get("source_pdf"),
            "numeroRAA": meta.get("numero_raa"),
            "dateRAA": meta.get("date_publication"),
            "origineRAA": origineRAA,
            "pagedébut": sum_entry.get("page_debut") if sum_entry else None,
            "pagefin": pagefin,
            "nombrepages": sum_entry.get("nb_pages") if sum_entry else None,
            "type": details_data.get("type"),
            "dateArrete": details_data.get("dateArrete"),
            "auteur": details_data.get("auteur"),
            "service": details_data.get("service", []),
            "signataire": details_data.get("signataire"),
            "lieu": details_data.get("lieu"),
            "visas": content_data.get("visas", []),
            "sur": content_data.get("sur"),
            "verbe": content_data.get("verbe"),
            "considerant": content_data.get("considerant", []),
            "dispositif": content_data.get("dispositif", {}),
            "annexes": extract_annexes(bloc_texte),
            "autre": [],
            "logos": "null",
            "voiesRecours": [],
        }

        # Écriture du JSON de l'arrêté dans le répertoire de sortie
        file_name = f"{base_id}-{idx:02d}.json"
        out_path = out_dir / file_name
        with out_path.open("w", encoding="utf-8") as fp:
            json.dump(doc_flat, fp, ensure_ascii=False, indent=2)

        print(f"done {out_path}")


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