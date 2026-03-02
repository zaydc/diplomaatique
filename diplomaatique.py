from pathlib import Path
import json
import argparse

from extractors.metadata import extract_metadata
from extractors.summary import extract_summary
from extractors.title_page import extract_title_pages
from extractors.visas_articles import extract_content
from extractors.details import extract_details

def diplomaatique(base_id: str, text: str, attrap_metadata: dict, out_dir_name:str) -> None:

    meta = extract_metadata(text, attrap_metadata)
    summaries     = {d["numero"]: d for d in extract_summary(text)}
    title_pages   = {d["numero"]: d for d in extract_title_pages(text)}
    content_data  = extract_content(text)
    details_data  = extract_details(text)

    ordered_nums = list(summaries) + [n for n in title_pages if n not in summaries]


    out_dir = Path(out_dir_name)
    for idx, numero in enumerate(ordered_nums, start=1):
        sum_entry = summaries.get(numero)
        title_entry = title_pages.get(numero)

        # Champs calculés
        pagefin = None
        if sum_entry and sum_entry.get("nb_pages") and sum_entry.get("page_debut"):
            pagefin = sum_entry["page_debut"] + sum_entry["nb_pages"] - 1

        origineRAA = None
        if meta.get("prefecture_name"):
            origineRAA = f"recueil des actes administratifs de la préfecture du {meta['prefecture_name']}"

        # Document aplati (format exemple)
        doc_flat = {
            "id": None,
            "titre": sum_entry.get("titre") if sum_entry else None,
            "numero": sum_entry.get("numero") if sum_entry else None,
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
            "annexes": [],
            "autre": [],
            "logos": None,
            "voiesRecours": []
        }

        file_name = f"{base_id}-{idx:02d}.json"
        out_path = out_dir / file_name
        with out_path.open("w", encoding="utf-8") as fp:
            json.dump(doc_flat, fp, ensure_ascii=False, indent=2)

        print(f"done {out_path}")


def cli() -> None:
    p = argparse.ArgumentParser(description="Extract actes from RAA and create one JSON files for each")
    p.add_argument("raa_txt", help="text file of the RAA (already OCR-extracted from the PDF)")
    p.add_argument("metadata", help="json file of the metadata associated to the RAA")
    p.add_argument("--output", help="output directory", nargs='?')
    args = p.parse_args()

    output = args.output if args.output else "output"
    out_dir = Path(output)
    out_dir.mkdir(parents=True, exist_ok=True)
    
    base_id = Path(args.raa_txt).stem
    text = Path(args.raa_txt).read_text(encoding="utf-8", errors="replace")
    with open(Path(args.metadata)) as json_file:
        metadata = json.load(json_file)
    diplomaatique(base_id,text,metadata,output)
    

#main
cli()