import streamlit as st
from pymongo import MongoClient
import re
 
# Configuration de la page
st.set_page_config(
    page_title="Diplomaatique - Actes administratifs",
    layout="wide",
)
 
# Style CSS personnalisé
st.markdown("""
<style>
.result-count { font-size: 0.9rem; color: #555; margin-bottom: 0.8rem; }
.section-header { font-weight: 600; color: #333; margin-top: 0.8rem; margin-bottom: 0.3rem; border-bottom: 1px solid #e0e0e0; padding-bottom: 0.2rem; }
.visa-item, .article-item, .considerant-item { font-size: 0.88rem; color: #444; padding: 0.3rem 0.6rem; border-left: 3px solid #ddd; margin-bottom: 0.3rem; }
.article-titre { font-weight: 600; margin-bottom: 0.1rem; }
.badge { display: inline-block; padding: 0.1rem 0.45rem; border-radius: 4px; font-size: 0.72rem; font-weight: 600; margin-right: 0.3rem; }
.badge-type  { background: #eef2ff; color: #3b5bdb; }
.badge-date  { background: #fff0f0; color: #c0392b; }
.badge-pages { background: #f0fdf4; color: #2d6a4f; }
.highlight { background: #ffe066; color: #1a1a1a; border-radius: 2px; padding: 0 2px; font-weight: 600; }
</style>
""", unsafe_allow_html=True)
 
 
# Connexion à la base de données MongoDB
@st.cache_resource  # Pour pas se reconnecter à chaque fois
def se_connecter():
    client = MongoClient("mongodb://localhost:27017/")  # Se connecte à MongoDB sur le port 27017
    return client["diplomaatique"]["arretes"]  # Va chercher la base 'diplomaatique' et la table 'arretes'
 
collection = se_connecter()
 
 
# Fonction pour récupérer les préfectures
@st.cache_data  # Pour éviter de recharger à chaque fois
def charger_prefectures():
    origines_brutes = collection.distinct("origineRAA")  # Cherche toutes les préfectures différentes
    dico = {}
    for origine in origines_brutes:
        if origine:
            # Regex pour trouver le nom de la préfecture (marche avec 'préfecture' ou 'prefecture')
            m = re.search(r'(pr[ée]fecture\s+.*)', origine, re.IGNORECASE)
            nom = m.group(1).capitalize() if m else origine.capitalize()  # Met la première lettre en majuscule
            dico[nom] = origine  # Garde le nom propre comme clé et l'original comme valeur
    return dico
 
@st.cache_data  # Pour ne pas recharger la liste à chaque fois
def charger_types():
    return sorted([t for t in collection.distinct("type") if t])  # Prend tous les types d'actes et les trie par ordre alphabétique
 
 
dico_prefectures = charger_prefectures()
liste_types      = charger_types()
 
 
# Fonction pour surligner les mots-clés
def surligner(texte, mot: str) -> str:
    """Surligne le mot qu'on cherche dans le texte."""
    if not isinstance(texte, str):
        texte = str(texte) if texte else ""  # Transforme en texte si c'est autre chose
    if not mot or not texte:
        return texte
    # Remplace le mot par la version en jaune (marche même si majuscules/minuscules)
    return re.sub(
        f"({re.escape(mot)})",  # Protège les caractères spéciaux du mot
        r'<mark class="highlight">\1</mark>',  # Met le mot en jaune
        texte,
        flags=re.IGNORECASE,  # Cherche même si majuscules ou minuscules
    )
 
 
# Barre latérale avec les filtres
with st.sidebar:
    st.markdown("## Filtres")
 
    # Filtre de la préfecture
    prefecture_choisie = st.selectbox(
        "Préfecture",
        ["Toute la France"] + sorted(dico_prefectures.keys()),
    )
 
    # Champ de recherche par mot-clé
    recherche_texte = st.text_input("Mot-clé (titre, auteur, visas, articles…)")
 
    # Filtre du type d'acte
    type_choisi = st.selectbox(
        "Type d'acte",
        ["Tous les types"] + liste_types,
    )
 
   
 
    rechercher = st.button("Rechercher", use_container_width=True)
 
 
# Titre principal de la page
st.markdown("# Diplomaatique - Actes administratifs")
st.caption("Exploration des recueils des actes administratifs (RAA) préfectoraux")
 
 
# Logique de recherche dans la base
if rechercher:
    requete: dict = {}
 
    # Application du filtre préfecture
    if prefecture_choisie != "Toute la France":
        requete["origineRAA"] = dico_prefectures[prefecture_choisie]
 
    # Application du filtre type d'acte
    if type_choisi != "Tous les types":
        requete["type"] = type_choisi
 
    # Recherche du mot-clé dans plusieurs endroits
    if recherche_texte.strip():
        pattern = {"$regex": recherche_texte.strip(), "$options": "i"}  # Cherche le mot sans tenir compte de la casse
        requete["$or"] = [  # $or veut dire : cherche dans AU MOINS UN de ces champs
            {"titre":                              pattern},  # Dans le titre de l'acte
            {"auteur":                             pattern},  # Dans le nom de l'auteur
            {"signataire":                         pattern},  # Dans le nom du signataire
            {"visas.visa":                         pattern},  # Dans la partie visas
            {"dispositif.articles.article.texte":  pattern},  # Dans les articles (c'est imbriqué)
            {"considerant.considerant":            pattern},  # Dans les considérants
            {"service.bureau":                     pattern},  # Dans les bureaux des services
            {"service.direction":                  pattern},  # Dans les directions des services
        ]
 
    
 
    resultats = list(
        collection.find(requete)
    )
 
    # Affichage des résultats
    st.markdown(f'<div class="result-count">{len(resultats)} résultat(s)</div>', unsafe_allow_html=True)
 
    if not resultats:
        st.info("Aucun résultat pour ces critères.")
    else:
        for doc in resultats:
            titre             = doc.get("titre", "Sans titre") or "Sans titre"
            date_arrete       = doc.get("dateArrete", "")
            numero            = doc.get("numero", "")
            auteur            = doc.get("auteur", "")
            signataire        = doc.get("signataire", "")
            lieu              = doc.get("lieu", "")
            type_acte         = doc.get("type", "")
            source            = doc.get("source", "")
            numero_raa        = doc.get("numeroRAA", "")
            date_raa          = doc.get("dateRAA", "")
            origine           = doc.get("origineRAA", "")
            numero_prefecture = doc.get("numeroPrefecture", "")
            page_debut        = doc.get("pageDebut")
            page_fin          = doc.get("pageFin")
            nb_pages          = doc.get("nombrePages")
 
            # Création des badges
            badges_html = ""
            if type_acte:
                badges_html += f'<span class="badge badge-type">{type_acte}</span>'
            if date_arrete:
                badges_html += f'<span class="badge badge-date">{date_arrete}</span>'
            if nb_pages:
                badges_html += f'<span class="badge badge-pages">{nb_pages} p.</span>'
 
            # Prépare le titre qui s'affiche quand on clique
            label = titre[:100] + ("…" if len(titre) > 100 else "")  # Coupe le titre s'il est trop long
            if numero:
                label += f"  ·  {numero}"  # Ajoute le numéro après le titre
 
            with st.expander(label):
                # Affichage des badges et métadonnées
                st.markdown(badges_html, unsafe_allow_html=True)
                meta_parts = []
                if auteur:
                    meta_parts.append(f"**Auteur :** {auteur}")
                if signataire and signataire != auteur:
                    meta_parts.append(f"**Signataire :** {signataire}")
                if numero_prefecture:
                    meta_parts.append(f"**Préfecture :** {numero_prefecture}")
                if lieu:
                    meta_parts.append(f"**Lieu :** {lieu}")
                if page_debut is not None:
                    pages_str = f"p. {page_debut}" + (f"–{page_fin}" if page_fin and page_fin != page_debut else "")  # Affiche p.1 ou p.1-5
                    meta_parts.append(f"**Pages :** {pages_str}")
                if source:
                    meta_parts.append(f"[Lien PDF]({source})")
                if meta_parts:
                    st.markdown("  ·  ".join(meta_parts))
 
                mot = recherche_texte.strip()
 
                # Section Services
                services = doc.get("service", [])
                if services:
                    st.markdown('<div class="section-header">Services</div>', unsafe_allow_html=True)
                    for svc in services:
                        # Cherche d'abord le bureau, sinon la direction, sinon le service
                        label_svc = svc.get("bureau") or svc.get("direction") or svc.get("service") or ""
                        if label_svc:
                            st.markdown(f"• {surligner(label_svc, mot)}", unsafe_allow_html=True)
 
                # Section Visas
                visas = doc.get("visas", [])
                if visas:
                    st.markdown('<div class="section-header">Visas</div>', unsafe_allow_html=True)
                    for v in visas:
                        texte = v.get("visa") or v.get("vu", "")  # Prend 'visa' ou 'vu' selon ce qui existe
                        if texte:
                            st.markdown(
                                f'<div class="visa-item">{surligner(texte, mot)}</div>',
                                unsafe_allow_html=True,
                            )
 
                # Section Considérants
                considerants = doc.get("considerant", [])
                if considerants:
                    st.markdown('<div class="section-header">Considérants</div>', unsafe_allow_html=True)
                    for c in considerants:
                        texte = c.get("considerant", "")
                        if texte:
                            st.markdown(
                                f'<div class="considerant-item">{surligner(texte, mot)}</div>',
                                unsafe_allow_html=True,
                            )
 
                # Section Dispositif
                sur   = doc.get("sur", "")  # De quoi parle l'arrêté
                verbe = doc.get("verbe", "")  # L'action (genre "arrête", "décide")
                articles = doc.get("dispositif", {}).get("articles", [])  # Va chercher les articles dans dispositif.articles
                if articles:
                    header = verbe.capitalize() if verbe else "Dispositif"  # Met le verbe en majuscule ou "Dispositif"
                    if sur:
                        header += f" — sur {sur}"  # Ajoute le sujet après le verbe
                    st.markdown(f'<div class="section-header">{header}</div>', unsafe_allow_html=True)
                    for art in articles:
                        contenu   = art.get("article", {})  # Prend le contenu de chaque article
                        art_titre = contenu.get("titre", "")  # Le numéro de l'article (ex: "Article 1")
                        art_texte = contenu.get("texte", "")  # Le texte complet de l'article
                        if art_titre:
                            st.markdown(
                                f'<div class="article-item"><div class="article-titre">Art. {surligner(art_titre, mot)}</div>{surligner(art_texte, mot)}</div>',
                                unsafe_allow_html=True,
                            )
                        elif art_texte:
                            st.markdown(
                                f'<div class="article-item">{surligner(art_texte, mot)}</div>',
                                unsafe_allow_html=True,
                            )
 
                # Section Voies de recours
                voies = doc.get("voiesRecours", [])
                if voies:
                    st.markdown('<div class="section-header">Voies de recours</div>', unsafe_allow_html=True)
                    for voie in voies:
                        st.markdown(f"• {surligner(voie, mot)}", unsafe_allow_html=True)
 
                # Section Annexes
                annexes = doc.get("annexes", [])
                if annexes:
                    st.markdown('<div class="section-header">Annexes</div>', unsafe_allow_html=True)
                    for annexe in annexes:
                        st.markdown(f"• {surligner(annexe, mot)}", unsafe_allow_html=True)
 
else:
    total = collection.estimated_document_count()  # Compte vite fait les documents (plus rapide)
    st.info(f"{total:,} arrêtés enregistrés. Choisissez tes filtres et clique sur **Rechercher**.")