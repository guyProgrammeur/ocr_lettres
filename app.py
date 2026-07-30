import os
import sys
import logging
import threading
import uuid
import json
from datetime import datetime
import time

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from werkzeug.utils import secure_filename
from ocr_service import traiter_pdf_complet
import db

# --- AJOUT POUR PYINSTALLER ---
def get_bundle_dir():
    if getattr(sys, 'frozen', False):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))

bundle_dir = get_bundle_dir()

app = Flask(__name__,
            template_folder=os.path.join(bundle_dir, 'templates'),
            static_folder=os.path.join(bundle_dir, 'static'))

app.secret_key = "secret_key_ocr_app_comext"

# Configuration des dossiers d'upload (en chemin absolu dynamique)
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Stockage des tâches
tasks = {}
tasks_lock = threading.Lock()

def extension_autorisee(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.before_request
def initialiser_base_donnees():
    if not getattr(app, '_db_initialisee', False):
        try:
            db.init_db()
            app._db_initialisee = True
        except Exception as e:
            print(f"Erreur d'initialisation BDD: {e}")

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def uploader_fichier():
    if 'file' not in request.files:
        return jsonify({'error': 'Aucun fichier fourni'}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({'error': 'Aucun fichier sélectionné'}), 400

    if file and extension_autorisee(file.filename):
        filename = secure_filename(file.filename)
        task_id = str(uuid.uuid4())
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], f"{task_id}_{filename}")
        file.save(filepath)
        
        with tasks_lock:
            tasks[task_id] = {
                'status': 'processing',
                'progress': 0,
                'result': None,
                'error': None,
                'filename': filename,
                'filepath': filepath,
                'created_at': datetime.now().isoformat()
            }
        
        # 🟢 CORRECTION : Passez 'app' directement au thread (pas de _get_current_object)
        thread = threading.Thread(
            target=traiter_ocr_en_arriere_plan, 
            args=(app, task_id, filepath, filename)
        )
        thread.daemon = True
        thread.start()
        
        return jsonify({'task_id': task_id, 'status': 'started'})
    
    return jsonify({'error': 'Format de fichier non autorisé'}), 400


def traiter_ocr_en_arriere_plan(app_instance, task_id, filepath, filename):
    """Fonction exécutée en arrière-plan avec le contexte applicatif."""
    with app_instance.app_context():
        try:
            with tasks_lock:
                tasks[task_id]['progress'] = 10
            
            # Traitement OCR complet
            donnees_extraites = traiter_pdf_complet(filepath)
            
            with tasks_lock:
                tasks[task_id]['progress'] = 80
                tasks[task_id]['result'] = {
                    'donnees': donnees_extraites,
                    'nom_fichier': filename
                }
                tasks[task_id]['progress'] = 100
                tasks[task_id]['status'] = 'completed'
            
        except Exception as e:
            with tasks_lock:
                tasks[task_id]['status'] = 'error'
                tasks[task_id]['error'] = str(e)
            print(f"❌ Erreur lors du traitement OCR: {str(e)}")


@app.route('/status/<task_id>')
def statut_traitement(task_id):
    with tasks_lock:
        if task_id not in tasks:
            return jsonify({'error': 'Tâche introuvable'}), 404
        
        task = tasks[task_id]
    
    if task['status'] == 'completed' and task['result']:
        return jsonify({
            'status': 'completed',
            'progress': 100,
            'redirect_url': url_for('verifier_lettre', task_id=task_id)
        })
    elif task['status'] == 'error':
        return jsonify({
            'status': 'error',
            'error': task['error']
        })
    else:
        return jsonify({
            'status': task['status'],
            'progress': task.get('progress', 0)
        })

@app.route('/verifier/<task_id>')
def verifier_lettre(task_id):
    with tasks_lock:
        if task_id not in tasks or tasks[task_id]['status'] != 'completed':
            flash("Aucune donnée trouvée pour cette tâche.", "warning")
            return redirect(url_for('index'))
        
        task = tasks[task_id]
        donnees_extraites = task['result']['donnees']
        nom_fichier = task['result']['nom_fichier']
    
    return render_template('verifier.html', 
                          donnees=donnees_extraites, 
                          nom_fichier=nom_fichier,
                          task_id=task_id)

@app.route('/sauvegarder', methods=['POST'])
def sauvegarder_lettre():
    try:
        nom_fichier = request.form.get('nom_fichier', '')
        task_id = request.form.get('task_id', '')
        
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
            "texte_brut": request.form.get('texte_brut', ''),
            "champs_supplementaires": champs_supp
        }

        row_id = db.sauvegarder_lettre(donnees, nom_fichier)
        
        with tasks_lock:
            if task_id in tasks:
                del tasks[task_id]
        
        flash(f"Lettre enregistrée avec succès sous l'ID #{row_id} !", "success")
        return redirect(url_for('historique'))

    except Exception as e:
        flash(f"Erreur lors de la sauvegarde : {str(e)}", "danger")
        return redirect(url_for('index'))

@app.route('/historique')
def historique():
    lettres = db.obtenir_toutes_les_lettres()
    return render_template('historique.html', lettres=lettres)

@app.route('/lettre/<int:lettre_id>')
def voir_lettre(lettre_id):
    lettre = db.obtenir_lettre_par_id(lettre_id)
    if not lettre:
        flash("Lettre introuvable.", "warning")
        return redirect(url_for('historique'))
    return render_template('details.html', lettre=lettre)