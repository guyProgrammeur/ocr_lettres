import os
import sys
import logging
from waitress import serve
from werkzeug.middleware.dispatcher import DispatcherMiddleware
from werkzeug.exceptions import NotFound

from app import app
import db

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Définition du sous-dossier et du port personnalisé
PREFIXE_URL = '/ocr-service'
PORT = 5053

# Middleware pour associer /ocr-service à l'application Flask
application = DispatcherMiddleware(NotFound(), {
    PREFIXE_URL: app
})

def initialiser_environnement():
    uploads_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
    os.makedirs(uploads_dir, exist_ok=True)
    try:
        db.init_db()
        logging.info("Base de données initialisée avec succès.")
    except Exception as e:
        logging.error(f"Erreur d'initialisation BDD : {e}")

if __name__ == '__main__':
    initialiser_environnement()
    
    print("=" * 65)
    print(f"🚀 SERVEUR WAITRESS DÉMARRÉ SUR LE PORT {PORT}")
    print(f"👉 Adresse locale : http://127.0.0.1:{PORT}{PREFIXE_URL}")
    print("=" * 65)

    # 127.0.0.1 restreint l'accès uniquement à la machine locale (securisé)
    serve(application, host='127.0.0.1', port=PORT, threads=8)