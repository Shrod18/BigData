# Brief : présentation de la plateforme BigData

**Public** : jury de soutenance (technique, pas spécialiste du domaine)
**Durée** : 8 minutes, 7 diapositives maximum
**Ton** : clair, sobre, professionnel
**Langue** : français

## Contenu attendu
1. **Titre** : « Plateforme BigData : ingestion, traitement et supervision »
2. **Objectif** : analyser en continu les logs d'agents IA (OpenCode)
3. **Architecture** : Redpanda (messages) → Arroyo (flux) → Spark → Iceberg sur RustFS (stockage)
4. **Exploitation** : dashboards Streamlit, transformations dbt, documentation Docsify, Langflow
5. **Automatisation RPA** : robot Robot Framework qui contrôle chaque interface, capture l'écran et publie OK/KO dans Redpanda
6. **Bilan** : ce qui fonctionne, limites (ressources mémoire sous WSL)
7. **Perspectives** : orchestration Airflow quotidienne, conception agentique de présentations

## Contraintes visuelles
- Format 16:9, une idée principale par diapositive
- Une palette de 3 couleurs maximum, polices lisibles en salle
