CREATE DATABASE IF NOT EXISTS `ocr_db` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `ocr_db`;

CREATE TABLE IF NOT EXISTS `lettres_derogation` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `reference` VARCHAR(255) NOT NULL,
  `date_document` VARCHAR(100) DEFAULT NULL,
  `objet` TEXT DEFAULT NULL,
  
  -- Colonnes métier dédiées
  `nom_importateur` VARCHAR(255) DEFAULT NULL,
  `numero_importateur` VARCHAR(100) DEFAULT NULL,
  `matiere_produit` TEXT DEFAULT NULL,
  `quantite` VARCHAR(100) DEFAULT NULL,
  `poste_tarifaire` VARCHAR(100) DEFAULT NULL,
  `duree_validite` VARCHAR(100) DEFAULT NULL,
  `numero_licence` VARCHAR(100) DEFAULT NULL,
  
  -- Champ fourre-tout pour stocker en JSON les champs non prévus ou mal orthographiés
  `champs_supplementaires` JSON DEFAULT NULL,
  
  -- Métadonnées
  `nom_fichier` VARCHAR(255) DEFAULT NULL,
  `date_enregistrement` DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;