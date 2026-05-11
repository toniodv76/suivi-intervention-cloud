SUIVI INTERVENTIONS - VERSION CLOUD RENDER

Champs : client, adresse, nature de l'intervention, urgence, statut, date.

Variables Render à créer :
ACCESS_CODE = h2otech
PYTHON_VERSION = 3.12.7
DATABASE_URL = URL interne PostgreSQL Render (optionnel mais recommandé)

Build command : pip install -r requirements.txt
Start command : gunicorn app:app

Routes :
/       = ajout et gestion
/ecran  = affichage atelier plein écran

Raspberry :
chromium --kiosk https://TON-LIEN-RENDER/ecran
