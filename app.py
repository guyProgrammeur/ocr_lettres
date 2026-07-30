import os
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from werkzeug.utils import secure_filename
from ocr_service import traiter_pdf_complet
import db

app = Flask(__name__)
app.secret_key = "secret_key_ocr_app_comext"

# Configuration des dossiers d'upload
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # Limite à 16 Mo

# Assurer l'existence du dossier d'upload
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def extension_autorisee(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.before_request
def initialiser_base_donnees():
    """Initialise la structure de la base de données au premier lancement."""
    if not getattr(app, '_db_initialisee', False):
        try:
            db.init_db()
            app._db_initialisee = True
        except Exception as e:
            app.logger.error(f"Erreur d'initialisation BDD: {e}")


@app.route('/')
def index():
    """Page d'accueil : Formulaire d'upload du document."""
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def uploader_fichier():
    """Traite le fichier PDF téléversé et renvoie les données extraites vers la page de vérification."""
    if 'file' not in request.files:
        flash("Aucun fichier n'a été fourni.", "danger")
        return redirect(url_for('index'))

    file = request.files['file']

    if file.filename == '':
        flash("Aucun fichier sélectionné.", "warning")
        return redirect(url_for('index'))

    if file and extension_autorisee(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        try:
            # Traitement OCR via RapidOCR + Regex Parser
            donnees_extraites = traiter_pdf_complet(filepath)
            
            # Affichage de la vue de prévisualisation/validation
            return render_template('verifier.html', donnees=donnees_extraites, nom_fichier=filename)

        except Exception as e:
            flash(f"Erreur lors du traitement OCR du fichier : {str(e)}", "danger")
            return redirect(url_for('index'))

    flash("Format de fichier non autorisé. Veuillez importer un PDF ou une image.", "danger")
    return redirect(url_for('index'))


@app.route('/sauvegarder', methods=['POST'])
def sauvegarder_lettre():
    """Récupère les données validées par l'utilisateur (y compris le texte brut) et les enregistre en BDD."""
    try:
        nom_fichier = request.form.get('nom_fichier', '')
        
        # Récupération des champs personnalisés / supplémentaires s'il y en a
        champs_supp = {}
        keys_supp = request.form.getlist('supp_key[]')
        vals_supp = request.form.getlist('supp_val[]')
        
        for k, v in zip(keys_supp, vals_supp):
            if k.strip():
                champs_supp[k.strip()] = v.strip()

        donnees = {
            "reference": request.form.get('reference', 'N/A'),
            "date_document": request.form.get('date_document', 'N/A'),
            "objet": request.form.get('objet', ''),
            "nom_importateur": request.form.get('nom_importateur', ''),
            "numero_importateur": request.form.get('numero_importateur', ''),
            "matiere_produit": request.form.get('matiere_produit', ''),
            "quantite": request.form.get('quantite', ''),
            "poste_tarifaire": request.form.get('poste_tarifaire', ''),
            "duree_validite": request.form.get('duree_validite', ''),
            "numero_licence": request.form.get('numero_licence', ''),
            "postes_entree": request.form.get('postes_entree', ''),
            # Récupération du texte brut soumis via le formulaire (textarea ou champ caché)
            "texte_brut": request.form.get('texte_brut', ''),
            "champs_supplementaires": champs_supp
        }

        row_id = db.sauvegarder_lettre(donnees, nom_fichier)
        flash(f"Lettre enregistrée avec succès sous l'ID #{row_id} !", "success")
        return redirect(url_for('historique'))

    except Exception as e:
        flash(f"Erreur lors de la sauvegarde : {str(e)}", "danger")
        return redirect(url_for('index'))


@app.route('/historique')
def historique():
    """Affiche la liste complète des lettres de dérogation enregistrées."""
    lettres = db.obtenir_toutes_les_lettres()
    return render_template('historique.html', lettres=lettres)


@app.route('/lettre/<int:lettre_id>')
def voir_lettre(lettre_id):
    """Affiche les détails d'une lettre spécifique enregistrée."""
    lettre = db.obtenir_lettre_par_id(lettre_id)
    if not lettre:
        flash("Lettre introuvable.", "warning")
        return redirect(url_for('historique'))
    return render_template('details.html', lettre=lettre)


if __name__ == '__main__':
    print("🚀 Lancement du serveur Web Flask OCR sur http://localhost:5000")
    app.run(host='0.0.0.0', port=5000, debug=True)