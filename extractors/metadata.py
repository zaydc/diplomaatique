import re

from typing import Optional, Dict

from datetime import datetime



# Dictionnaire de correspondance des mois français

MONTHS = {

    "JANVIER": "01",

    "FÉVRIER": "02",

    "FEVRIER": "02",

    "MARS": "03",

    "AVRIL": "04",

    "MAI": "05",

    "JUIN": "06",

    "JUILLET": "07",

    "AOÛT": "08",

    "AOUT": "08",

    "SEPTEMBRE": "09",

    "OCTOBRE": "10",

    "NOVEMBRE": "11",

    "DÉCEMBRE": "12",

    "DECEMBRE": "12",

}



# Liste des départements métropolitains + Mayotte (non exhaustive)

PREFECTURES: Dict[str, str] = {

    "01": "Ain",

    "02": "Aisne",

    "03": "Allier",

    "04": "Alpes‑de‑Haute‑Provence",

    "05": "Hautes‑Alpes",

    "06": "Alpes‑Maritimes",

    "07": "Ardèche",

    "08": "Ardennes",

    "09": "Ariège",

    "10": "Aube",

    "11": "Aude",

    "12": "Aveyron",

    "13": "Bouches‑du‑Rhône",

    "14": "Calvados",

    "15": "Cantal",

    "16": "Charente",

    "17": "Charente‑Maritime",

    "18": "Cher",

    "19": "Corrèze",

    "2A": "Corse‑du‑Sud",

    "2B": "Haute‑Corse",

    "21": "Côte‑d'Or",

    "22": "Côtes‑d'Armor",

    "23": "Creuse",

    "24": "Dordogne",

    "25": "Doubs",

    "26": "Drôme",

    "27": "Eure",

    "28": "Eure‑et‑Loir",

    "29": "Finistère",

    "30": "Gard",

    "31": "Haute‑Garonne",

    "32": "Gers",

    "33": "Gironde",

    "34": "Hérault",

    "35": "Ille‑et‑Vilaine",

    "36": "Indre",

    "37": "Indre‑et‑Loire",

    "38": "Isère",

    "39": "Jura",

    "40": "Landes",

    "41": "Loir‑et‑Cher",

    "42": "Loire",

    "43": "Haute‑Loire",

    "44": "Loire‑Atlantique",

    "45": "Loiret",

    "46": "Lot",

    "47": "Lot‑et‑Garonne",

    "48": "Lozère",

    "49": "Maine‑et‑Loire",

    "50": "Manche",

    "51": "Marne",

    "52": "Haute‑Marne",

    "53": "Mayenne",

    "54": "Meurthe‑et‑Moselle",

    "55": "Meuse",

    "56": "Morbihan",

    "57": "Moselle",

    "58": "Nièvre",

    "59": "Nord",

    "60": "Oise",

    "61": "Orne",

    "62": "Pas‑de‑Calais",

    "63": "Puy‑de‑Dôme",

    "64": "Pyrénées‑Atlantiques",

    "65": "Hautes‑Pyrénées",

    "66": "Pyrénées‑Orientales",

    "67": "Bas‑Rhin",

    "68": "Haut‑Rhin",

    "69": "Rhône",

    "70": "Haute‑Saône",

    "71": "Saône‑et‑Loire",

    "72": "Sarthe",

    "73": "Savoie",

    "74": "Haute‑Savoie",

    "75": "Paris",

    "76": "Seine‑Maritime",

    "77": "Seine‑et‑Marne",

    "78": "Yvelines",

    "79": "Deux‑Sèvres",

    "80": "Somme",

    "81": "Tarn",

    "82": "Tarn‑et‑Garonne",

    "83": "Var",

    "84": "Vaucluse",

    "85": "Vendée",

    "86": "Vienne",

    "87": "Haute‑Vienne",

    "88": "Vosges",

    "89": "Yonne",

    "90": "Territoire de Belfort",

    "91": "Essonne",

    "92": "Hauts‑de‑Seine",

    "93": "Seine‑Saint‑Denis",

    "94": "Val‑de‑Marne",

    "95": "Val‑d'Oise",

    "976": "Mayotte",

}





def extract_numero_raa(text: str, source_url: Optional[str]) -> Optional[str]:

    """

    Extrait le numéro du RAA depuis l'URL ou le texte.



    Format cible : "01-2024-001" (département-année-compteur).

    """

    if source_url:

        m = re.search(r"(\d{2}-\d{4}-\d{3})", source_url)

        if m:

            return m.group(1)

    m2 = re.search(r"\bN[°ºo]?\s*(\d{2}-\d{4}-\d{3})", text, flags=re.IGNORECASE)

    if m2:

        return m2.group(1)

    return None





def extract_metadata(text: str, attrap_metadata) -> Dict[str, Optional[str]]:

    """

    Construit le dictionnaire de métadonnées globales pour un RAA.



    Contient :

    - URL du PDF source,

    - numéro du RAA,

    - date de publication,

    - code département + nom de la préfecture.

    """

    metadata: Dict[str, Optional[str]] = {

        "source_pdf": attrap_metadata["url"],

        "numero_raa": None,

        "date_publication": None,

        "prefecture_id": None,

        "prefecture_name": None,

    }



    # Extraction du numéro RAA

    # TODO: évaluer si utilisation systématique de extract_numero_raa(text, attrap_metadata['url'])

    match = re.search(r"N°\s*(\S+)", text)

    if match:

        numero = match.group(1)

        metadata["numero_raa"] = numero

        # Extraction du code département depuis le numéro
        dept_code = numero.split('-')[0] if '-' in numero else numero[:2]

        # Normalisation : zero-padding des codes numériques (ex: "8" -> "08"),
        # en préservant les codes corses "2A"/"2B".
        if dept_code.isdigit():
            dept_code = dept_code.zfill(2)
        else:
            dept_code = dept_code.upper()

        metadata["prefecture_id"] = dept_code

        metadata["prefecture_name"] = PREFECTURES.get(dept_code, "Unknown")



    # Date de publication du recueil (unique par RAA)

    match = re.search(r"PUBLI[ÉE]\s+LE\s+(\d{1,2})\s+(\w+)\s+(\d{4})", text, re.IGNORECASE)

    if match:

        day, month_str, year = match.groups()

        month_num = MONTHS.get(month_str.upper())

        if month_num:

            metadata["date_publication"] = f"{year}-{month_num.zfill(2)}-{int(day):02d}"



    return metadata

