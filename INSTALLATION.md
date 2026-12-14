# Intégration dbt

Copier les fichiers à la racine de ~/BigData en conservant l'arborescence. Ne pas remplacer le dossier dbt_bigdata : ajouter seulement macros/export_dashboard.sql.

- La navigation Streamlit comporte une page dbt. Elle lit un cache JSON local, sans démarrer Spark dans Streamlit.
- Le worker lance `dbt build --threads 1`, puis `dbt run-operation export_dashboard` si le build réussit. Les deux tables Gold sont interrogées via dbt/Spark ; les résultats et le lineage réel sont mis en cache. Les aperçus sont limités à 500 lignes par table, les comptes portent sur la table entière. Le graphique s'adapte aux colonnes réelles du mart.
- `start-all.sh` lance le worker ; premier build automatique après 120 secondes, puis 3600 secondes entre tentatives. Si la RAM disponible est inférieure à 1500 Mio ou l'export Spark batch est actif, le build est reporté. Avec la pile streaming complète, il peut être nécessaire de lancer dbt séparément.
- `DBT_INTERVAL_SECONDS=0 ./start-all.sh` : worker actif, builds uniquement à la demande depuis Streamlit.
- `stop-all.sh` arrête Streamlit puis le worker dbt et son processus Spark avant RustFS. Il conserve les volumes. Les autres services existants sont conservés dans les scripts.

## Test isolé (recommandé avec 3,7 Gio de RAM)

```bash
cd ~/BigData
./stop-all.sh
docker compose up -d --no-deps rustfs
.venv-dbt/bin/python dbt_worker.py --once
.venv/bin/python -m streamlit run dashboard.py --server.headless true --server.fileWatcherType none
```

Puis http://localhost:8501. Le mode ponctuel ne permet pas de demander un autre build depuis l'interface : utiliser le worker démarré par start-all.sh pour cela.

Logs : `~/.local/state/bigdata/dbt-worker.log`, `dbt-service.log`. Cache : `~/.local/state/bigdata/dashboard_cache/dbt_data.json`, `dbt_status.json`. Aucun mot de passe n'est ajouté au code ; dbt utilise le profil existant.

Les fichiers SQL des modèles et profiles.yml n'ont pas été fournis : le test réel contre RustFS doit confirmer le fonctionnement de la macro et des transformations. Aucune modification de leurs schémas ou de leurs matérialisations.
