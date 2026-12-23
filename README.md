# Tableaux de bord KPI — application d'analyse de fichiers Excel

Application web (FastAPI + React) qui génère des tableaux de bord interactifs à partir de fichiers Excel
(`.xlsx`, `.xlsm`, `.xls`) en français. **Chaque fichier = un tableau de bord indépendant.**
Tous les chiffres sont calculés par le backend ; le frontend ne fait qu'afficher.

## Prérequis
- Python 3.11 ou plus récent
- Node.js 18 ou plus récent (uniquement pour compiler l'interface)

## Installation (une seule fois)
```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows : .venv\Scripts\activate
pip install -r requirements.txt

cd ../frontend
npm install
npm run build                        # compile l'interface dans frontend/dist
```

## Démarrage (une seule commande)
```bash
cd backend
uvicorn app.main:app --port 8000
```
Ouvrez ensuite **http://127.0.0.1:8000**. Les données (base SQLite, fichiers téléversés) sont dans `backend/data/`
(variable `KPI_DATA_DIR` pour changer d'emplacement) et survivent aux redémarrages.

### Mode développement (rechargement automatique)
```bash
cd backend  && uvicorn app.main:app --reload --port 8000
cd frontend && npm run dev           # http://localhost:5173 (l'API est redirigée vers le port 8000)
```

## Tests
```bash
cd backend  && python -m pytest      # calculs, filtres, formules, API, versions
cd frontend && npm test              # formatage français, disposition, figures
```

## Utilisation
1. **Nouveau fichier** : le fichier est analysé ; vérifiez types, avertissements de qualité, nettoyage appliqué et aperçu,
   choisissez la feuille et la ligne d'en-tête si besoin, puis « Générer le tableau de bord ».
2. **Filtres** (panneau de gauche) : valeurs multiples, plages numériques, dates, recherche texte. Ils s'appliquent
   à tous les indicateurs et graphiques.
3. **Personnaliser** : ajouter/modifier/supprimer des indicateurs (y compris formules, ex. `SOMME([Prix]*[Quantité])`)
   et des graphiques, glisser pour réorganiser, changer la largeur. Tout est enregistré automatiquement.
4. **Versions** : remplacer les données en conservant la configuration, ou conserver l'historique et basculer entre versions.

## Règles de calcul (identiques partout)
- Les valeurs manquantes sont ignorées par somme, moyenne, médiane, min et max ; la moyenne divise par le nombre de valeurs renseignées.
- Somme d'un ensemble vide = 0 ; moyenne/médiane/min/max d'un ensemble vide = « — ».
- Les identifiants et colonnes texte ne peuvent pas être additionnés ni moyennés.
- Le nettoyage ne supprime jamais de lignes, ne modifie pas la casse, ne comble pas les valeurs manquantes. Le fichier d'origine n'est jamais modifié.
- Arrondi commercial (0,5 → supérieur) comme Excel ; nombres `1 250,50`, dates `JJ/MM/AAAA`.

## Structure
`backend/app` : `services/` (excel, nettoyage, analyse, agrégations, filtres, KPI, formules, graphiques, versions),
`api/routes/`, `models/`, `schemas/`. `frontend/src` : `pages/`, `components/`, `utils/`, `services/api.js`.
"# KPI_dashboard" 
