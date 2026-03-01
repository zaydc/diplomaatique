from pathlib import Path
import json
import argparse

from extractors.metadata import extract_metadata
from extractors.summary import extract_summary
from extractors.title_page import extract_title_pages
from extractors.content import extract_content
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
        doc = {
            "metadata": meta,
            "summary": summaries.get(numero),
            "title_page": title_pages.get(numero),
            "content": content_data,
            "details": details_data,
        }
        file_name = f"{base_id}-{idx:02d}.json"
        out_path = out_dir / file_name
        with out_path.open("w", encoding="utf-8") as fp:
            json.dump(doc, fp, ensure_ascii=False, indent=2)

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