import re

def parser_lettre_comext(texte_brut):
    """
    Extrait les données structurées d'une lettre d'autorisation d'importation du Commerce Extérieur.
    """
    
    # 1. Extraction de la Référence (Tolérant aux erreurs OCR sur le manuscrit)
    # Cherche le motif /CAB/MIN.COMEXT/ ou assimilé
    ref_match = re.search(r'N[^\n]*?/CAB/MIN\.COMEXT/[^\n]+', texte_brut, re.IGNORECASE)
    reference = ref_match.group(0).strip() if ref_match else "N/A"
    
    # Nettoyage facultatif : si on sait que 'N.J2.' est en fait la partie manuscrite mal lue
    # reference = re.sub(r'N\.[A-Za-z0-9\.]+\/', 'N° .../', reference)

    # 2. Extraction de la Date
    # Capture '2 7 MAY 2026', '27/05/2026', etc.
    date_match = re.search(r'(?:le\s*)([0-9\s]{1,4}\s+[A-Za-zÉéûÛa-z]+\s+\d{4}|\d{1,2}[\/\.-]\d{1,2}[\/\.-]\d{2,4})', texte_brut, re.IGNORECASE)
    date_document = date_match.group(1).strip() if date_match else "N/A"

    # 3. Extraction de l'Objet
    objet_match = re.search(r'Objet\s*:\s*([^\n]+(?:\n[^\n]+)?)', texte_brut, re.IGNORECASE)
    if objet_match:
        objet = objet_match.group(1).split("Monsieur")[0].replace('\n', ' ').strip()
    else:
        objet = "N/A"

    # 4. Extraction des champs à tirets (Nom importateur, Licences, Quantité, etc.)
    elements = []
    lines = texte_brut.split('\n')
    
    current_key = None
    current_val = ""

    for line in lines:
        line_str = line.strip()
        if not line_str:
            continue

        # Détection d'un élément commençant par un tiret ou mot-clé connu
        # (ex: Nom de l'importateur, Numero des Licences, Quantite, Matiere, Postes d'entree, Duree)
        is_tiret = re.match(r'^[\-–—\*•]\s*', line_str)
        is_known_key = any(line_str.startswith(k) for k in ["Nom de", "Numero", "Numéro", "Quantite", "Quantité", "Matiere", "Matière", "Poste", "Duree", "Durée"])

        if is_tiret or is_known_key:
            # Enregistrer l'élément précédent si existant
            if current_key:
                elements.append({'cle': current_key, 'valeur': current_val.strip()})
            
            # Nettoyer le tiret du début
            clean_line = re.sub(r'^[\-–—\*•]\s*', '', line_str)
            
            if ':' in clean_line:
                parts = clean_line.split(':', 1)
                current_key = parts[0].strip()
                current_val = parts[1].strip()
            else:
                current_key = clean_line.strip()
                current_val = ""

        elif current_key:
            # Si la ligne suivante ne commence pas par un tiret, c'est la suite du champ (ex: multi-lignes)
            # On s'arrête si on retombe sur le paragraphe de fin ("Le Directeur General...")
            if "Le Directeur General" in line_str or "Veuillez agreer" in line_str:
                elements.append({'cle': current_key, 'valeur': current_val.strip()})
                current_key = None
                current_val = ""
            else:
                current_val += " " + line_str

    # Ajouter le dernier champ extrait
    if current_key:
        elements.append({'cle': current_key, 'valeur': current_val.strip()})

    return {
        "reference": reference,
        "date_document": date_document,
        "objet": objet,
        "elements": elements
    }