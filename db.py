import json
import logging
import pymysql

# Configuration de la connexion MySQL
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'ocr_db',
    'port': 3306,
    'charset': 'utf8mb4',
    'cursorclass': pymysql.cursors.DictCursor
}

def get_connection():
    """Établit et retourne une connexion à la base de données MySQL."""
    return pymysql.connect(**DB_CONFIG)


def init_db():
    """Initialise la base de données et la table avec le schéma complet."""
    conn = pymysql.connect(
        host=DB_CONFIG['host'],
        user=DB_CONFIG['user'],
        password=DB_CONFIG['password'],
        charset=DB_CONFIG['charset']
    )
    try:
        with conn.cursor() as cursor:
            # Création de la base de données
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_CONFIG['database']}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
            cursor.execute(f"USE `{DB_CONFIG['database']}`;")

            # Création de la table avec la colonne texte_brut
            create_table_sql = """
            CREATE TABLE IF NOT EXISTS `lettres_derogation` (
              `id` INT AUTO_INCREMENT PRIMARY KEY,
              `reference` VARCHAR(255) NOT NULL,
              `date_document` VARCHAR(100) DEFAULT NULL,
              `objet` TEXT DEFAULT NULL,
              
              -- Colonnes métiers principales
              `nom_importateur` VARCHAR(255) DEFAULT NULL,
              `numero_importateur` VARCHAR(100) DEFAULT NULL,
              `matiere_produit` TEXT DEFAULT NULL,
              `quantite` VARCHAR(100) DEFAULT NULL,
              `poste_tarifaire` VARCHAR(100) DEFAULT NULL,
              `duree_validite` VARCHAR(100) DEFAULT NULL,
              `numero_licence` VARCHAR(100) DEFAULT NULL,
              `postes_entree` VARCHAR(255) DEFAULT NULL,
              
              -- Champ texte brut complet extrait par l'OCR
              `texte_brut` LONGTEXT DEFAULT NULL,
              
              -- Champ fourre-tout pour stocker en JSON les champs non prévus
              `champs_supplementaires` JSON DEFAULT NULL,
              
              -- Métadonnées de fichier
              `nom_fichier` VARCHAR(255) DEFAULT NULL,
              `date_enregistrement` DATETIME DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """
            cursor.execute(create_table_sql)
        conn.commit()
        print("✅ Base de données et table 'lettres_derogation' initialisées avec succès.")
    finally:
        conn.close()


def sauvegarder_lettre(data, nom_fichier):
    """
    Insère une lettre extraite en base de données avec son texte brut.
    """
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            # Récupération du texte brut
            texte_brut = data.get("texte_brut") or data.get("raw_text", "")
            
            # LOG de debug
            logging.info(f"Sauvegarde - Texte brut reçu: {len(texte_brut)} caractères")
            logging.info(f"Premiers 50 caractères: {texte_brut[:50] if texte_brut else 'VIDE'}")
            
            sql = """
                INSERT INTO lettres_derogation (
                    reference, date_document, objet, 
                    nom_importateur, numero_importateur, matiere_produit,
                    quantite, poste_tarifaire, duree_validite, numero_licence,
                    postes_entree, texte_brut, champs_supplementaires, nom_fichier
                ) VALUES (
                    %(reference)s, %(date_document)s, %(objet)s,
                    %(nom_importateur)s, %(numero_importateur)s, %(matiere_produit)s,
                    %(quantite)s, %(poste_tarifaire)s, %(duree_validite)s, %(numero_licence)s,
                    %(postes_entree)s, %(texte_brut)s, %(champs_supplementaires)s, %(nom_fichier)s
                )
            """
            
            # Préparation des données pour l'insertion
            data_to_insert = {
                "reference": data.get("reference", "N/A"),
                "date_document": data.get("date_document", "N/A"),
                "objet": data.get("objet", "N/A"),
                "nom_importateur": data.get("nom_importateur", ""),
                "numero_importateur": data.get("numero_importateur", ""),
                "matiere_produit": data.get("matiere_produit", ""),
                "quantite": data.get("quantite", ""),
                "poste_tarifaire": data.get("poste_tarifaire", ""),
                "duree_validite": data.get("duree_validite", ""),
                "numero_licence": data.get("numero_licence", ""),
                "postes_entree": data.get("postes_entree", ""),
                "texte_brut": texte_brut,  # Utiliser la variable locale
                "champs_supplementaires": json.dumps(data.get("champs_supplementaires", {}), ensure_ascii=False),
                "nom_fichier": nom_fichier
            }

            cursor.execute(sql, data_to_insert)
            row_id = cursor.lastrowid
        conn.commit()
        
        logging.info(f"✅ Lettre #{row_id} sauvegardée avec texte_brut de {len(texte_brut)} caractères")
        return row_id
        
    except Exception as e:
        conn.rollback()
        logging.error(f"Erreur lors de la sauvegarde BDD: {str(e)}")
        raise e
    finally:
        conn.close()
        

def obtenir_toutes_les_lettres():
    """Récupère l'historique de toutes les lettres enregistrées."""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM lettres_derogation ORDER BY id DESC")
            lettres = cursor.fetchall()
            
            for lettre in lettres:
                if lettre.get('champs_supplementaires'):
                    try:
                        lettre['champs_supplementaires'] = json.loads(lettre['champs_supplementaires'])
                    except (json.JSONDecodeError, TypeError):
                        lettre['champs_supplementaires'] = {}
            return lettres
    finally:
        conn.close()


def obtenir_lettre_par_id(lettre_id):
    """Récupère une lettre spécifique par son ID."""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM lettres_derogation WHERE id = %s", (lettre_id,))
            lettre = cursor.fetchone()
            if lettre and lettre.get('champs_supplementaires'):
                try:
                    lettre['champs_supplementaires'] = json.loads(lettre['champs_supplementaires'])
                except (json.JSONDecodeError, TypeError):
                    lettre['champs_supplementaires'] = {}
            return lettre
    finally:
        conn.close()


if __name__ == "__main__":
    print("⏳ Test d'initialisation de la base de données...")
    init_db()