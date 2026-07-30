import fitz  # PyMuPDF
from rapidocr_onnxruntime import RapidOCR
import numpy as np
import cv2
import re

# Initialisation unique du moteur OCR
engine = RapidOCR()

def pretraiter_image(img_array):
    """
    Prétraitement doux :
    1. Grayscale
    2. Accentuation du contraste (CLAHE)
    3. Légère accentuation des contours (Sharpening)
    """
    gray = cv2.cvtColor(img_array, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    contrast = clahe.apply(gray)

    kernel = np.array([[0, -1, 0],
                       [-1, 5, -1],
                       [0, -1, 0]])
    sharpened = cv2.filter2D(contrast, -1, kernel)

    return cv2.cvtColor(sharpened, cv2.COLOR_GRAY2BGR)


def extraire_texte_pdf(pdf_path):
    """
    PDF -> Images -> Prétraitement OpenCV -> RapidOCR
    """
    doc = fitz.open(pdf_path)
    texte_complet = ""

    for page_num in range(len(doc)):
        page = doc[page_num]
        pix = page.get_pixmap(dpi=200)
        
        img_array = np.frombuffer(pix.tobytes("png"), dtype=np.uint8)
        img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)

        img_nettoyee = pretraiter_image(img)
        result, _ = engine(img_nettoyee)

        if result:
            lignes_page = [line[1] for line in result]
            texte_complet += "\n".join(lignes_page) + "\n"

    doc.close()
    return texte_complet


def corriger_reference_manuscrite(ref_brute):
    """
    Nettoie les confusions classiques de l'OCR sur les chiffres manuscrits du préfixe.
    """
    if '/CAB/' in ref_brute:
        parts = ref_brute.split('/CAB/')
        prefixe = parts[0].replace('J', '7').replace('I', '1').replace('O', '0')
        prefixe = re.sub(r'[^0-9°N/]', '', prefixe)
        return f"N° {prefixe}/CAB/{parts[1]}"
    return ref_brute


def parser_lettre_comext(texte_brut):
    """
    Extrait la référence, la date, l'objet, mappe les colonnes métiers dédiées (avec tolérance aux typos)
    et capture les champs imprévus dans 'champs_supplementaires'.
    """
    
    # 1. Référence
    ref_match = re.search(r'N[^\n]*?/CAB/[^\n]+', texte_brut, re.IGNORECASE)
    reference = corriger_reference_manuscrite(ref_match.group(0).strip()) if ref_match else "N/A"

    # 2. Date
    date_match = re.search(r'(?:le\s*)([0-9\s]{1,4}\s+[A-Za-zÉéûÛa-z]+\s+\d{4}|\d{1,2}[\/\.-]\d{1,2}[\/\.-]\d{2,4})', texte_brut, re.IGNORECASE)
    date_document = date_match.group(1).strip() if date_match else "N/A"

    # 3. Objet
    objet_match = re.search(r'Objet\s*:\s*([^\n]+(?:\n[^\n]+)?)', texte_brut, re.IGNORECASE)
    objet = objet_match.group(1).split("Monsieur")[0].replace('\n', ' ').strip() if objet_match else "N/A"
    objet = re.sub(r'^\s*:\s*', '', objet)

    # Structure du dictionnaire prêt pour BDD
    donnees = {
        "reference": reference,
        "date_document": date_document,
        "objet": objet,
        "nom_importateur": "",
        "numero_importateur": "",
        "matiere_produit": "",
        "quantite": "",
        "poste_tarifaire": "",
        "duree_validite": "",
        "numero_licence": "",
        "postes_entree": "",
        "champs_supplementaires": {}
    }

    # Motifs tolérants aux erreurs humaines, pluriel/singulier et collements OCR
    PATTERNS = {
        "nom_importateur": r'Nom\s*d[eé]\s*l[\’\']?\s*importateur',
        "numero_importateur": r'Num[eéèa]?ro\s*d[eé]\s*l[\’\']?\s*importateur',
        "matiere_produit": r'Mati[eèé]re|Produit',
        "quantite": r'Qu?a[nt]{1,2}it[eé]',
        "poste_tarifaire": r'Poste\s*tari[fa]aire',
        "duree_validite": r'Dur[eéè]e',
        "numero_licence": r'Num[eéèa]?ro\s*d[eé]\s*la\s*licence|Licence',
        "postes_entree": r'Postes?\s*d[\’\']?\s*entr[eé]e|Bureaux?\s*d[eé]?\s*douane'
    }

    def nettoyer_valeur(val_str):
        return re.sub(r'^\s*[:;=]\s*', '', val_str).strip()

    lines = texte_brut.split('\n')
    
    # Mots-clés élargis pour garantir la détection même au pluriel ou sans tiret
    mots_cles = ["Nom", "Num", "Qu", "Mat", "Pos", "Dur", "Lic", "Bur", "Poste", "Postes", "Bureau", "Bureaux"]

    current_key = None
    current_val = ""

    def mapper_cle_valeur(cle, val):
        val_clean = nettoyer_valeur(val)
        cle_clean = cle.strip()
        trouve = False
        
        # Vérification si la clé correspond à une colonne connue
        for field_name, pattern in PATTERNS.items():
            if re.search(pattern, cle_clean, re.IGNORECASE):
                donnees[field_name] = val_clean
                trouve = True
                break
        
        # Si c'est un champ non prévu / non reconnu
        if not trouve and cle_clean:
            if not any(stop in cle_clean.lower() for stop in ['objet', 'référence', 'reference', 'n°', 'ministre', 'directeur']):
                donnees["champs_supplementaires"][cle_clean] = val_clean

    for line in lines:
        line_str = line.strip()
        if not line_str:
            continue

        is_tiret = re.match(r'^[\-–—\*•]\s*', line_str)
        is_known_key = any(line_str.lower().startswith(k.lower()) for k in mots_cles)

        if is_tiret or is_known_key:
            if current_key:
                mapper_cle_valeur(current_key, current_val)
            
            clean_line = re.sub(r'^[\-–—\*•]\s*', '', line_str)
            if ':' in clean_line:
                parts = clean_line.split(':', 1)
                current_key = parts[0].strip()
                current_val = parts[1].strip()
            else:
                current_key = clean_line.strip()
                current_val = ""

        elif current_key:
            if any(term in line_str for term in ["Le Directeur General", "Veuillez agreer", "est tenu d’enregistrer"]):
                mapper_cle_valeur(current_key, current_val)
                current_key = None
                current_val = ""
            else:
                current_val += " " + line_str

    if current_key:
        mapper_cle_valeur(current_key, current_val)

    return donnees


def traiter_pdf_complet(pdf_path):
    texte_brut = extraire_texte_pdf(pdf_path)
    return parser_lettre_comext(texte_brut)


if __name__ == "__main__":
    nom_fichier = "DER.pdf"
    print(f"⏳ Traitement de {nom_fichier} en cours...\n")
    
    texte_brut = extraire_texte_pdf(nom_fichier)
    donnees = parser_lettre_comext(texte_brut)
    print(texte_brut)

    print("--- DONNÉES STRUCTURÉES PRÊTES POUR BDD ---")
    print("Référence          :", donnees['reference'])
    print("Date               :", donnees['date_document'])
    print("Objet              :", donnees['objet'])
    print("Nom Importateur    :", donnees['nom_importateur'])
    print("N° Importateur     :", donnees['numero_importateur'])
    print("Matière / Produit  :", donnees['matiere_produit'])
    print("Quantité           :", donnees['quantite'])
    print("Poste Tarifaire    :", donnees['poste_tarifaire'])
    print("Durée de Validité  :", donnees['duree_validite'])
    print("N° Licence         :", donnees['numero_licence'])
    print("Postes d'Entrée    :", donnees['postes_entree'])
    
    print("\nChamps Supplémentaires (JSON) :")
    for k, v in donnees['champs_supplementaires'].items():
        print(f"  • {k} -> {v}")