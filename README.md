# Projet BigData

## Presentation

Ce projet met en place une petite infrastructure **Big Data / Data Lake en local**.

L'objectif est de reproduire simplement le fonctionnement d'une architecture de données complète :

- production de données ;
- ingestion de fichiers et de logs ;
- stockage compatible S3 ;
- traitement avec Apache Spark ;
- organisation des données avec Apache Iceberg ;
- conservation des données en Parquet ;
- supervision avec Streamlit ;
- documentation avec Docsify.

Le flux principal actuellement implémenté est :

```text
OpenCode
   ↓
Fichiers / logs
   ↓
Scripts de synchronisation
   ↓
RustFS / S3
   ↓
Apache Spark
   ↓
Transformations
   ↓
Apache Iceberg
   ↓
Iceberg Warehouse
   ↓
Parquet + Metadata + Snapshots
   ↓
Cache local
   ↓
Streamlit
   ↓
Dashboard / BI
```

La documentation fonctionne en parallèle :

```text
README.md
   ↓
Docsify
   ↓
Documentation web
```

Docsify ne participe pas au traitement des données. Il sert uniquement à présenter la documentation du projet.

---

<a id="infrastructure"></a>

# 1. Infrastructure

## OpenCode

OpenCode est utilisé comme assistant de développement.

Il permet notamment de :

- lire les fichiers du projet ;
- créer ou modifier du code ;
- aider à corriger des erreurs ;
- produire des fichiers et des logs.

Dans l'infrastructure, OpenCode peut également être considéré comme une **source de données**.

---

## Dossier BigData

Le dossier principal du projet est :

```bash
~/BigData
```

Il regroupe les scripts, la configuration, le dashboard et la documentation.

Structure simplifiée :

```text
BigData/
├── README.md
├── dashboard.py
├── spark_iceberg.py
├── spark_dashboard_export.py
├── rustfs_dashboard_export.py
├── sync-opencode-log.sh
├── sync-opencode-s3.sh
├── docker-compose.yml
├── start-all.sh
├── stop-all.sh
├── status-all.sh
├── docs/
│   ├── index.html
│   ├── README.md
│   ├── _sidebar.md
│   └── .nojekyll
└── .venv/
```

---

## Docker

Docker permet d'exécuter une application dans un **conteneur**, c'est-à-dire un environnement isolé qui regroupe l'application et ce dont elle a besoin pour fonctionner.

Dans ce projet, Docker sert principalement à lancer **RustFS** de manière isolée, reproductible et simple à démarrer ou arrêter.

Le fichier :

```text
docker-compose.yml
```

contient la configuration nécessaire au démarrage du service.

Le service RustFS utilise notamment :

| Élément | Valeur |
|---|---|
| Image | `rustfs/rustfs:latest` |
| Volume | `rustfs-data` monté dans `/data` |
| API S3 | `localhost:9000` |
| Console web | `localhost:9001` |

Commandes utiles :

```bash
docker compose up -d
docker compose ps
docker compose logs -f rustfs
docker compose down
```

Le volume n'est pas supprimé par `docker compose down`.

Les données RustFS restent donc disponibles lors du prochain démarrage.

---

## RustFS

RustFS est le système de stockage principal du projet.

Il fournit une API compatible avec **Amazon S3**. S3 est un modèle de stockage objet : au lieu d'organiser les données comme un disque classique, les fichiers sont enregistrés sous forme d'objets dans des **buckets**. Ici, RustFS reproduit ce fonctionnement en local.

Le bucket principal est :

```text
s3://opencode-data
```

RustFS peut stocker différents types de données :

- fichiers du projet ;
- logs OpenCode ;
- fichiers JSON ;
- fichiers Parquet ;
- métadonnées Iceberg ;
- données produites par Spark.

Adresses utilisées :

```text
API S3 :
http://localhost:9000

Interface RustFS :
http://localhost:9001
```

En résumé :

```text
RustFS = stockage objet compatible S3
```

### Organisation des objets

Le bucket utilisé par le projet est `opencode-data`.

Les préfixes principaux sont :

| Préfixe | Contenu | Catégorie |
|---|---|---|
| `logs/` | Logs OpenCode synchronisés | Logs OpenCode |
| `spark-warehouse/` | Données et métadonnées Iceberg | Iceberg / Spark |
| autres chemins | Fichiers du projet | Projet / fichiers |

RustFS conserve les objets dans son volume Docker et les expose par son API compatible S3.

### Accès S3

Configuration locale utilisée :

```text
Endpoint : http://127.0.0.1:9000
Région   : us-east-1
Bucket   : opencode-data
```

Exemples :

```bash
aws --profile rustfs \
  --endpoint-url http://localhost:9000 \
  s3 ls

aws --profile rustfs \
  --endpoint-url http://localhost:9000 \
  s3 ls s3://opencode-data/

aws --profile rustfs \
  --endpoint-url http://localhost:9000 \
  s3 ls s3://opencode-data/logs/
```

L'option `--endpoint-url` est importante : sans elle, AWS CLI tente de contacter AWS au lieu de RustFS.

---

## AWS CLI

AWS CLI est un outil en ligne de commande permettant de manipuler des services compatibles AWS, notamment S3.

Dans ce projet, il permet de communiquer avec RustFS grâce à son API compatible S3.

Exemple :

```bash
aws --profile rustfs \
  --endpoint-url http://localhost:9000 \
  s3 ls
```

Dans ce projet, cette commande communique avec **RustFS en local** et non avec Amazon AWS.

---

## Synchronisation

Des scripts permettent d'envoyer automatiquement certains fichiers vers RustFS.

Par exemple :

```text
sync-opencode-log.sh
```

sert à synchroniser les logs OpenCode.

Le principe général est :

```text
OpenCode / fichiers locaux
          ↓
script de synchronisation
          ↓
       RustFS / S3
```

Cette étape correspond au chargement des données brutes dans le stockage S3.

---

## Apache Spark

Apache Spark est le moteur de traitement des données. Un moteur de traitement permet de lire des données, d'appliquer des opérations dessus puis de produire un résultat exploitable.

Dans ce projet, Spark exécute les transformations nécessaires avant l'écriture ou l'analyse des données Iceberg.

Son rôle est différent de RustFS :

```text
RustFS = stockage
Spark  = traitement
```

Spark peut notamment :

- lire des données ;
- nettoyer les données ;
- filtrer des informations ;
- sélectionner des colonnes ;
- compter des lignes ;
- regrouper des données ;
- exécuter des requêtes SQL ;
- lire et écrire des tables Iceberg.

Dans ce projet, Spark fonctionne localement sur la machine.

Il n'est pas lancé en permanence.

Il est utilisé lorsqu'un traitement ou une actualisation des données Spark / Iceberg est demandé.

### Configuration locale

```text
master                 local[*]
Spark UI du test       http://localhost:4040
Spark UI de l'export   désactivée
shuffle.partitions     4 pour l'export du dashboard
```

Dépendances principales utilisées :

```text
org.apache.iceberg:iceberg-spark-runtime-4.1_2.13:1.11.0
org.apache.hadoop:hadoop-aws:3.4.2
```

Lors de la première exécution, Spark peut télécharger ces JAR depuis Maven.

### Lancer un test Spark complet

```bash
cd ~/BigData
source .venv/bin/activate
python spark_iceberg.py
```

Le script peut créer le namespace, créer la table, insérer une ligne, lire les données et afficher les snapshots.

---

## PySpark

PySpark est l'interface Python d'Apache Spark. Il permet donc d'écrire les traitements Spark directement en Python plutôt qu'en Scala ou en Java.

```text
Python
   ↓
PySpark
   ↓
Apache Spark
```

Les scripts Python du projet peuvent ainsi lancer des traitements Spark sans utiliser directement Scala ou Java.

---

## Apache Iceberg

Apache Iceberg est un **format de table pour Data Lake**. Il ajoute une structure de table au-dessus de fichiers stockés dans S3 et permet notamment de gérer le schéma, les versions, les snapshots et les écritures transactionnelles.

Dans ce projet, Iceberg organise les données du Data Lake sous forme de tables.

Il ne remplace ni RustFS ni Spark.

```text
RustFS  = stockage
Spark   = traitement
Iceberg = organisation des tables
```

Une table Iceberg peut être composée de plusieurs fichiers physiques tout en étant manipulée comme une seule table.

Exemple de table utilisée dans le projet :

```text
rustfs.opencode.logs
```

Schéma :

```text
timestamp
session_id
type
content
source_file
```

### Catalogue et entrepôt

Spark déclare un catalogue Iceberg nommé `rustfs` :

```text
Catalogue : rustfs
Type      : HadoopCatalog
Entrepôt  : s3a://opencode-data/spark-warehouse
Namespace : rustfs.opencode
Table     : rustfs.opencode.logs
```

Le chemin `s3a://` permet à Hadoop et Spark d'utiliser le connecteur S3A.

Les fichiers de données, les manifests et les métadonnées sont stockés dans RustFS.

Aucun serveur Iceberg séparé n'est nécessaire.

### Schéma de la table

| Colonne | Type | Utilisation |
|---|---|---|
| `timestamp` | `TIMESTAMP` | Date et heure de l'événement |
| `session_id` | `STRING` | Identifiant de session |
| `type` | `STRING` | Type de contenu ou d'événement |
| `content` | `STRING` | Contenu du log |
| `source_file` | `STRING` | Fichier d'origine |

Exemple de création SQL :

```sql
CREATE NAMESPACE IF NOT EXISTS rustfs.opencode;

CREATE TABLE IF NOT EXISTS rustfs.opencode.logs (
    timestamp TIMESTAMP,
    session_id STRING,
    type STRING,
    content STRING,
    source_file STRING
) USING iceberg;
```

Lecture :

```sql
SELECT *
FROM rustfs.opencode.logs
ORDER BY timestamp DESC;
```

Historique :

```sql
SELECT committed_at, snapshot_id, operation
FROM rustfs.opencode.logs.snapshots
ORDER BY committed_at DESC;
```

---

## Parquet

Parquet est un format de fichier **colonnaire** : les valeurs d'une même colonne sont stockées ensemble. Cette organisation est particulièrement adaptée aux analyses, car Spark peut lire uniquement les colonnes nécessaires sans parcourir toutes les données.

Il est donc utilisé pour stocker efficacement les données des tables Iceberg.

Il est notamment :

- compact ;
- compressé ;
- rapide à lire ;
- adapté aux traitements analytiques.

Les données d'une table Iceberg sont principalement stockées dans des fichiers Parquet.

---

## Metadata et snapshots Iceberg

Iceberg conserve également des **métadonnées**, c'est-à-dire des informations qui décrivent la table : son schéma, ses fichiers, ses versions et son état courant.

Un **snapshot** correspond à un état précis de la table à un instant donné. Lorsqu'une écriture est validée, Iceberg peut créer un nouveau snapshot sans remplacer brutalement l'état précédent.

Elles permettent notamment de savoir :

- quels fichiers appartiennent à la table ;
- quelles colonnes existent ;
- quel est l'état actuel de la table ;
- quels anciens états sont disponibles.

Les **snapshots** représentent différents états de la table au fil du temps.

```text
Snapshot 1
10 lignes

Snapshot 2
20 lignes

Snapshot 3
30 lignes
```

Chaque écriture Iceberg produit un nouvel état cohérent de la table.

Les snapshots permettent donc de suivre l'historique des opérations.

---

## Transactions ACID

Apache Iceberg apporte des garanties transactionnelles de type **ACID** au niveau des tables.

Une transaction correspond à une opération logique qui doit être appliquée de manière fiable. Les propriétés ACID évitent par exemple qu'une écriture partielle laisse la table dans un état incohérent.

ACID signifie :

- **Atomicité** : une opération est appliquée complètement ou pas du tout ;
- **Cohérence** : la table reste dans un état valide ;
- **Isolation** : les opérations concurrentes ne doivent pas produire un état incohérent ;
- **Durabilité** : une écriture validée reste conservée.

Le principe est :

```text
Apache Spark
     ↓
Apache Iceberg
     ↓
Transactions ACID
     ↓
Snapshots + Metadata
     ↓
Iceberg Warehouse / S3
```

---

<a id="dashboard-streamlit"></a>

# 2. Dashboard Streamlit

Streamlit permet d'afficher l'état du projet dans une interface web.

Adresse :

```text
http://localhost:8501
```

Le dashboard permet notamment de consulter :

| Page | Utilité |
|---|---|
| Vue générale | État global de l'infrastructure |
| Stockage S3 | Informations sur RustFS |
| Iceberg | Données et snapshots Iceberg |
| Spark | Résultats des traitements Spark |
| OpenCode | Logs et activité OpenCode |

Streamlit sert principalement à la **supervision** et à la **visualisation**.

---

<a id="cache-du-dashboard"></a>

# 3. Cache du dashboard

Un **cache** conserve temporairement un résultat déjà calculé afin d'éviter de refaire le même traitement à chaque affichage.

Le dashboard ne lance donc pas directement tous les traitements lourds à chaque ouverture ou changement de page.

Les informations calculées par RustFS et Spark sont enregistrées dans un cache local :

```text
~/.local/state/bigdata/dashboard_cache/
```

Le principe est :

```text
RustFS / Spark
      ↓
calcul des statistiques
      ↓
cache local
      ↓
Streamlit
```

Cela permet au dashboard de rester réactif même lorsque l'analyse RustFS ou Spark prend du temps.

### Fichiers générés

| Fichier | Producteur | Contenu |
|---|---|---|
| `rustfs_status.json` | Export RustFS | État du dernier inventaire |
| `rustfs_summary.json` | Export RustFS | Volumétrie, catégories et extensions |
| `rustfs_recent.csv` | Export RustFS | Objets récemment modifiés |
| `rustfs_logs.csv` | Export RustFS | Logs OpenCode détectés |
| `spark_status.json` | Export Spark | État, erreur éventuelle et compteurs |
| `iceberg_rows.csv` | Export Spark | Aperçu des données Iceberg |
| `snapshots.csv` | Export Spark | Historique des snapshots |
| `spark_stats.csv` | Export Spark | Nombre de lignes par type |
| `spark_activity.csv` | Export Spark | Activité regroupée dans le temps |

---

<a id="export-rustfs"></a>

# 4. Export RustFS

Le script :

```text
rustfs_dashboard_export.py
```

analyse RustFS en arrière-plan.

Il peut notamment calculer :

- le nombre d'objets ;
- le volume total ;
- le nombre de logs ;
- le nombre d'objets liés à Iceberg ;
- les types de fichiers présents ;
- les fichiers les plus volumineux ;
- l'activité du stockage.

Les résultats sont enregistrés dans le cache local.

Dans le dashboard, le bouton :

```text
Actualiser RustFS
```

permet de relancer cet inventaire.

---

<a id="export-spark-et-iceberg"></a>

# 5. Export Spark et Iceberg

Le script :

```text
spark_dashboard_export.py
```

lance Spark en dehors de Streamlit.

Il permet notamment de récupérer :

- le nombre de lignes d'une table Iceberg ;
- les snapshots ;
- les statistiques par type ;
- l'activité dans le temps ;
- un aperçu des données.

Les résultats sont enregistrés dans le cache local.

Dans le dashboard, le bouton :

```text
Actualiser Spark / Iceberg
```

permet de lancer ce traitement.

---

<a id="documentation-docsify"></a>

# 6. Documentation Docsify

Docsify est un outil qui transforme des fichiers Markdown en documentation web navigable.

Dans ce projet, il permet d'afficher cette documentation sous forme de site sans modifier le fonctionnement de l'infrastructure Big Data.

Son rôle est différent de Streamlit :

```text
Streamlit = supervision de l'infrastructure
Docsify   = documentation du projet
```

La documentation Docsify est stockée dans :

```text
~/BigData/docs/
```

Structure :

```text
docs/
├── index.html
├── README.md
├── _sidebar.md
└── .nojekyll
```

`docs/README.md` contient toute la documentation.

`docs/_sidebar.md` contient le menu de navigation.

`docs/index.html` charge Docsify.

Docsify est chargé depuis un CDN, ce qui évite de devoir l'installer globalement avec npm.

La documentation est servie localement avec Python :

```bash
python3 -m http.server 3000 --directory docs
```

Adresse :

```text
http://localhost:3000
```

Cette commande est intégrée dans `start-all.sh`.

---

<a id="navigation-docsify"></a>

# 7. Navigation Docsify

La navigation utilise un seul fichier :

```text
docs/README.md
```

Les grandes sections disposent d'ancres HTML explicites.

Exemple :

```markdown
<a id="infrastructure"></a>

# 1. Infrastructure
```

Le `_sidebar.md` peut donc pointer vers ces ancres.

Configuration recommandée dans `docs/index.html` :

```javascript
window.$docsify = {
  name: 'Projet BigData',
  loadSidebar: true,
  subMaxLevel: 0,
  auto2top: true
}
```

`subMaxLevel: 0` évite que Docsify ajoute automatiquement tous les sous-titres dans le menu.

---

<a id="environnement-python"></a>

# 8. Environnement Python

Le projet utilise un environnement virtuel Python :

```text
~/BigData/.venv
```

Il contient notamment :

```text
pyspark
streamlit
boto3
pandas
```

Activation manuelle :

```bash
cd ~/BigData
source .venv/bin/activate
```

---

<a id="demarrage"></a>

# 9. Demarrage

Le script principal est :

```text
start-all.sh
```

Il permet de démarrer l'infrastructure avec une seule commande :

```bash
cd ~/BigData
./start-all.sh
```

Il démarre notamment :

- l'environnement Python ;
- RustFS ;
- OpenCode Serve ;
- la synchronisation des logs et des fichiers ;
- Streamlit ;
- Docsify ;
- l'inventaire RustFS en arrière-plan ;
- Redpanda et sa console ;
- les topics temps réel `opencode.logs.arroyo2` et `opencode.processed.arroyo2` ;
- le producteur `redpanda_producer.py` ;
- Arroyo Cluster ;
- Spark Structured Streaming 3.5.9 vers Iceberg.

Une fois le projet démarré :

```text
Docsify :
http://localhost:3000

Streamlit :
http://localhost:8501

RustFS API :
http://localhost:9000

RustFS interface :
http://localhost:9001

Redpanda Console :
http://localhost:8080

Kafka API :
127.0.0.1:19092

Arroyo :
http://localhost:5115
```

Le démarrage respecte l'ordre de dépendance du flux temps réel : Redpanda est lancé avant Arroyo et Spark, puis le script vérifie que Kafka répond sur `127.0.0.1:19092`.

---

<a id="arret"></a>

# 10. Arret

Le script :

```text
stop-all.sh
```

permet d'arrêter l'infrastructure.

Utilisation :

```bash
cd ~/BigData
./stop-all.sh
```

Il arrête notamment :

- Streamlit ;
- Docsify ;
- OpenCode ;
- les scripts de synchronisation ;
- le producteur Redpanda ;
- Spark Structured Streaming ;
- Arroyo Cluster et ses workers ;
- Redpanda et sa console ;
- l'inventaire RustFS ;
- les autres services prévus par le script.

---

<a id="verification"></a>

# 11. Verification

Le script :

```text
status-all.sh
```

permet de vérifier l'état des services.

Utilisation :

```bash
cd ~/BigData
./status-all.sh
```

Le script de statut doit permettre de vérifier séparément RustFS, Redpanda, Arroyo, Spark Streaming, Streamlit et les autres services du projet.

Pour le flux temps réel complet, Redpanda, Arroyo et Spark Structured Streaming doivent être actifs en même temps.

---

<a id="commandes-utiles"></a>

# 12. Commandes utiles

## Demarrer le projet

```bash
cd ~/BigData
./start-all.sh
```

## Arreter le projet

```bash
cd ~/BigData
./stop-all.sh
```

## Verifier les services

```bash
cd ~/BigData
./status-all.sh
```

## Lancer uniquement Docsify

```bash
cd ~/BigData
python3 -m http.server 3000 --directory docs
```

## Afficher les buckets RustFS

```bash
aws --profile rustfs \
  --endpoint-url http://localhost:9000 \
  s3 ls
```

## Afficher le contenu du bucket principal

```bash
aws --profile rustfs \
  --endpoint-url http://localhost:9000 \
  s3 ls s3://opencode-data/
```

## Activer l'environnement Python

```bash
cd ~/BigData
source .venv/bin/activate
```

---

<a id="ports"></a>

# 13. Ports

| Service | Port | Adresse |
|---|---:|---|
| Docsify | 3000 | `http://localhost:3000` |
| Streamlit | 8501 | `http://localhost:8501` |
| RustFS API S3 | 9000 | `http://localhost:9000` |
| RustFS interface | 9001 | `http://localhost:9001` |
| Redpanda Console | 8080 | `http://localhost:8080` |
| Kafka API | 19092 | `127.0.0.1:19092` |
| Schema Registry | 18081 | `http://localhost:18081` |
| Redpanda Admin API | 19644 | `http://localhost:19644` |
| Arroyo API / Console | 5115 | `http://localhost:5115` |
| Operaton | 8085 | `http://localhost:8085/operaton/app/` |

---

<a id="ci-cd"></a>

# 14. CI / CD avec GitHub Actions

Le projet utilise **GitHub Actions** pour automatiser une partie des vérifications à chaque modification envoyée sur GitHub.

## CI

La **CI**, ou *Continuous Integration* (intégration continue), consiste à vérifier automatiquement qu'une nouvelle modification du code ne casse pas le projet.

Le workflow est stocké dans :

```text
.github/workflows/ci.yml
```

Il est déclenché lors :

```text
git push
```

ou lorsqu'une Pull Request est ouverte vers la branche `main`.

Le principe est :

```text
Modification du projet
        ↓
      git push
        ↓
      GitHub
        ↓
   GitHub Actions
        ↓
       test
        ↓
┌───────────────────────────────┐
│ Vérification Python           │
│ Vérification scripts Shell    │
│ Vérification Docker Compose   │
│ Vérification Docsify          │
└───────────────────────────────┘
        ↓
      Résultat
        ↓
   ✅ succès / ❌ erreur
```

Le job principal s'appelle :

```text
test
```

Lorsque GitHub affiche :

```text
✅ test
```

cela signifie que toutes les vérifications du workflow se sont terminées correctement.

### Vérification du code Python

La CI vérifie la syntaxe des principaux fichiers Python avec :

```bash
python -m py_compile
```

Les fichiers contrôlés sont notamment :

```text
dashboard.py
spark_dashboard_export.py
rustfs_dashboard_export.py
spark_iceberg.py
create_iceberg.py
test_iceberg.py
```

Cette étape permet de détecter automatiquement une erreur de syntaxe avant d'utiliser le projet.

### Vérification des scripts Shell

Les scripts Shell sont contrôlés avec :

```bash
bash -n
```

Cela permet de vérifier leur syntaxe sans réellement les exécuter.

Les scripts contrôlés comprennent notamment :

```text
start-all.sh
stop-all.sh
status-all.sh
sync-opencode-log.sh
```

### Vérification de Docker Compose

La commande :

```bash
docker compose config
```

permet de vérifier que le fichier :

```text
docker-compose.yml
```

est correctement formé.

La CI ne démarre pas obligatoirement toute l'infrastructure à cette étape : elle vérifie d'abord que sa configuration Docker est valide.

### Vérification de Docsify

La CI vérifie également que les fichiers essentiels de la documentation existent :

```text
docs/index.html
docs/README.md
docs/_sidebar.md
```

Cela évite par exemple de publier une version du projet dans laquelle la documentation Docsify serait incomplète.

### Consultation sur GitHub

Les résultats sont visibles dans l'onglet :

```text
GitHub
  ↓
Actions
  ↓
CI BigData
  ↓
test
```

Un symbole vert indique que les vérifications ont réussi.

---

## CD

Le **CD**, ou *Continuous Delivery / Continuous Deployment*, correspond à l'étape qui suit la CI.

Son objectif est de déployer automatiquement une version du projet après validation des tests.

Dans le projet actuel, la **CI est mise en place**, mais le déploiement automatique complet n'est pas encore activé.

Le démarrage du projet reste réalisé localement avec :

```bash
cd ~/BigData
./start-all.sh
```

Une évolution possible serait d'utiliser un **runner GitHub Actions auto-hébergé** dans WSL.

Le principe serait alors :

```text
git push
   ↓
GitHub Actions
   ↓
CI : tests automatiques
   ↓
tests OK
   ↓
runner WSL
   ↓
git pull
   ↓
./stop-all.sh
   ↓
./start-all.sh
   ↓
nouvelle version déployée
```

Cette partie constitue donc le **CD cible** du projet.

### Etat actuel

```text
CI  : ✅ mise en place avec GitHub Actions
CD  : ⏳ non automatisé pour le moment
```

Cette séparation est importante : le projet possède déjà une intégration continue fonctionnelle, tandis que le déploiement continu pourra être ajouté plus tard si nécessaire.

---

<a id="architecture-etl"></a>

# 15. Architecture Extract, Transform et Load

Le projet peut être décrit simplement avec une logique de type **ETL**.

ETL signifie **Extract, Transform, Load** :
- **Extract** : récupérer les données depuis leur source ;
- **Transform** : nettoyer, filtrer, regrouper ou modifier les données ;
- **Load** : écrire le résultat dans la destination choisie.

Dans ce projet, les données brutes sont d'abord chargées dans RustFS/S3, puis Spark réalise les transformations avant l'écriture dans Iceberg.

```text
             EXTRACT
                │
                ▼
       OpenCode / fichiers
                │
                ▼
     scripts de synchronisation
                │
                ▼
          RustFS / S3
                │
                │
                ▼
            TRANSFORM
          Apache Spark
                │
                ▼
              LOAD
                │
                ▼
         Apache Iceberg
                │
                ▼
       Iceberg Warehouse
                │
       Parquet + Metadata
        + Snapshots ACID
                │
                ▼
         Streamlit / BI
```

## Extract

La partie **Extract** consiste à récupérer les données produites par les sources. L'objectif est de rendre ces données disponibles pour la suite du pipeline, sans encore réaliser les transformations analytiques principales.

Dans le projet :

```text
OpenCode
   ↓
fichiers / logs
   ↓
scripts de synchronisation
```

Les données sont ensuite envoyées dans RustFS.

---

## Inputs S3

Un **input** correspond à une donnée d'entrée du pipeline. Ici, les inputs sont principalement les fichiers et logs déposés dans le stockage S3.

Les données brutes sont chargées dans :

```text
s3://opencode-data/
```

RustFS constitue donc la couche de stockage S3 du projet.

```text
Fichiers / logs
      ↓
RustFS / S3
      ↓
Apache Spark
```

---

## Transform

La partie **Transform** correspond au traitement des données afin de les rendre propres, cohérentes et exploitables.

Dans ce projet, cette étape est réalisée par Apache Spark.

Spark peut notamment effectuer :

- nettoyage ;
- filtrage ;
- sélection de colonnes ;
- changement de format ;
- regroupement ;
- agrégation ;
- calcul de statistiques ;
- préparation des données avant leur écriture.

```text
RustFS / S3
     ↓
Apache Spark
     ↓
Transform
```

---

## Load

Le **Load** correspond à l'étape où les données transformées sont écrites dans leur destination finale ou analytique.

Dans ce projet, le Load correspond à l'écriture des données transformées dans Apache Iceberg.

```text
Apache Spark
     ↓
Load
     ↓
Apache Iceberg
     ↓
Iceberg Warehouse
```

Le warehouse est stocké dans :

```text
s3a://opencode-data/spark-warehouse
```

Il ne s'agit pas d'un serveur supplémentaire.

C'est une zone du bucket S3 utilisée par Iceberg.

---

## Iceberg Warehouse

Un **warehouse** est l'emplacement de stockage utilisé par Iceberg pour conserver les fichiers physiques de ses tables : données Parquet, métadonnées, manifests et snapshots.

Dans ce projet, le warehouse correspond à la zone `s3a://opencode-data/spark-warehouse` stockée dans RustFS.

Le warehouse contient notamment :

```text
Iceberg Warehouse
│
├── fichiers Parquet
├── metadata
├── manifests
└── snapshots
```

Il faut distinguer les rôles :

```text
Iceberg
→ organise et versionne les tables

RustFS / S3
→ stocke physiquement les fichiers

Spark
→ lit, transforme et écrit les données
```

---

## ACID

Les propriétés **ACID** garantissent qu'une modification de table est appliquée de manière fiable et cohérente, même en cas d'échec ou d'opérations concurrentes.

Iceberg apporte ces propriétés transactionnelles aux tables.

```text
Spark
  ↓
Iceberg
  ↓
Transactions ACID
  ↓
Snapshots + Metadata
  ↓
Warehouse S3
```

Cela permet notamment de conserver des états cohérents des tables et un historique des écritures.

---

## Restitution

La **restitution** correspond au moment où les résultats préparés sont présentés à l'utilisateur sous une forme lisible : indicateurs, tableaux ou graphiques.

Une fois les données organisées dans Iceberg, elles peuvent être lues et analysées par Spark.

Les résultats utiles au dashboard sont ensuite exportés vers un cache local.

```text
Iceberg Warehouse
       ↓
     Spark
       ↓
statistiques / agrégations
       ↓
   Cache local
       ↓
   Streamlit / BI
```

Dans l'architecture actuelle, aucune base de restitution supplémentaire n'est nécessaire.

---

<a id="architecture-finale"></a>
# 14. Architecture finale

```text
                         SOURCES / OpenCode
                                │
                 ┌──────────────┴──────────────┐
                 │                             │
              BATCH                        TEMPS RÉEL
                 │                             │
              RustFS                       Redpanda
                 │                  opencode.logs.arroyo2
            Spark Batch                       │
                 │                          Arroyo
                 │                    ┌────────┴────────┐
                 │                    │                 │
                 │             RustFS / Parquet      Redpanda
                 │          arroyo/processed/   opencode.processed.arroyo2
                 │                                      │
                 │                         Spark Structured Streaming
                 │                                      │
                 └──────────────────┬───────────────────┘
                                    │
                               Apache Iceberg
                                    │
                           Parquet + metadata
                                    │
                                  RustFS
                                    │
                                Streamlit
```

Docsify reste indépendant du traitement des données et sert à présenter la documentation.

---

<a id="fonctionnement-global"></a>

# 17. Fonctionnement global

```text
1. OpenCode crée ou modifie une donnée
                ↓
2. Les scripts batch peuvent synchroniser les fichiers vers RustFS
                ↓
3. Pour le temps réel, `redpanda_producer.py` publie les nouvelles lignes dans `opencode.logs.arroyo2`
                ↓
4. Arroyo consomme ce topic avec un parallélisme de 3
                ↓
5. Arroyo écrit une branche en Parquet dans `s3://opencode-data/arroyo/processed/`
                ↓
6. Arroyo republie aussi les événements transformés dans `opencode.processed.arroyo2`
                ↓
7. Spark Structured Streaming consomme `opencode.processed.arroyo2`
                ↓
8. Spark parse le JSON et convertit le timestamp
                ↓
9. Spark écrit les données dans `rustfs.opencode.logs_stream`
                ↓
10. Iceberg organise la table, les métadonnées et les snapshots
                ↓
11. RustFS conserve les fichiers Parquet et le warehouse Iceberg
                ↓
12. Spark calcule les statistiques nécessaires au dashboard
                ↓
13. Les résultats sont placés dans le cache local
                ↓
14. Streamlit affiche les résultats
```

Docsify reste indépendant du flux de données :

```text
Documentation Markdown
        ↓
      Docsify
        ↓
Documentation web
```

---

<a id="resume-des-technologies"></a>

# 18. Resume des technologies

| Technologie | Rôle |
|---|---|
| OpenCode | Produit et modifie des fichiers et des logs |
| Docker | Exécute RustFS dans un conteneur |
| Docker Compose | Configure et démarre RustFS |
| RustFS | Stocke les données via S3 |
| Redpanda | Broker Kafka-compatible utilisé pour le streaming temps réel |
| Arroyo | Moteur de traitement streaming entre Redpanda et les sinks Kafka / Parquet |
| AWS CLI | Communique avec RustFS |
| Scripts de synchronisation | Chargent les fichiers dans S3 |
| Apache Spark | Lit, transforme et analyse les données |
| Spark Structured Streaming | Consomme `opencode.processed.arroyo2` et alimente Iceberg en continu |
| PySpark | Permet d'utiliser Spark avec Python |
| Apache Iceberg | Organise et versionne les tables |
| Iceberg Warehouse | Zone S3 contenant les tables Iceberg |
| Parquet | Stocke les données |
| Metadata / Manifests | Décrivent les tables Iceberg |
| Snapshots | Conservent l'historique des tables |
| ACID | Garantit la cohérence transactionnelle des tables |
| Boto3 | Permet à Python de communiquer avec RustFS |
| Cache local | Conserve les statistiques du dashboard |
| Streamlit | Affiche le dashboard / BI |
| Docsify | Affiche la documentation du projet |
| GitHub Actions | Exécute automatiquement la CI du projet |
| CI | Vérifie automatiquement le code, les scripts, Docker Compose et Docsify |
| CD | Déploiement automatique prévu comme évolution du projet |
| `start-all.sh` | Démarre l'infrastructure |
| `stop-all.sh` | Arrête l'infrastructure |
| `status-all.sh` | Vérifie l'état de l'infrastructure |

---

<a id="depannage"></a>

# 19. Depannage

## RustFS ne repond pas

```bash
docker compose ps
docker compose logs --tail=100 rustfs
curl -I http://127.0.0.1:9000
ss -ltn | grep -E ':9000|:9001'
```

---

## Bucket incorrect

```bash
aws --profile rustfs \
  --endpoint-url http://127.0.0.1:9000 \
  s3 ls

aws --profile rustfs \
  --endpoint-url http://127.0.0.1:9000 \
  s3 ls s3://opencode-data/
```

---

## Spark ne demarre pas

Consulter :

```bash
cat ~/.local/state/bigdata/spark-export.log
cat ~/.local/state/bigdata/dashboard_cache/spark_status.json
```

Les causes fréquentes sont :

- environnement `.venv` non disponible ;
- RustFS inaccessible ;
- dépendances Iceberg/Hadoop non téléchargées ;
- mauvaise configuration du warehouse.

---

## La table Iceberg est introuvable

Vérifier :

```text
Bucket    : opencode-data
Entrepôt  : s3a://opencode-data/spark-warehouse
Table     : rustfs.opencode.logs
```

---

## Le dashboard affiche d'anciennes donnees

Le dashboard lit le cache et ne recalcule pas systématiquement les données à chaque affichage.

Pour supprimer uniquement le cache :

```bash
rm -f ~/.local/state/bigdata/dashboard_cache/*.csv
rm -f ~/.local/state/bigdata/dashboard_cache/*.json
```

Cette opération ne supprime aucune donnée dans RustFS.

---

## Kafka / Redpanda ne répond pas sur le port 19092

Vérifier :

```bash
nc -vz 127.0.0.1 19092
docker ps --filter name=redpanda-0
```

Si nécessaire :

```bash
cd ~/BigData
./start-redpanda.sh
```

---

## Arroyo ne reçoit aucun message

Vérifier que Redpanda est démarré avant Arroyo et que les topics sont visibles depuis le listener externe :

```bash
source ~/BigData/.venv-spark35/bin/activate
python - <<'PY'
from confluent_kafka.admin import AdminClient
a = AdminClient({"bootstrap.servers": "127.0.0.1:19092"})
for name in sorted(a.list_topics(timeout=5).topics):
    print(name)
PY
```

Les topics utilisés par la chaîne validée sont :

```text
opencode.logs.arroyo2
opencode.processed.arroyo2
```

---

## Vérifier les fichiers Parquet produits par Arroyo

```bash
aws --profile rustfs \
  --endpoint-url http://localhost:9000 \
  s3 ls s3://opencode-data/arroyo/processed/ --recursive
```

---

## Vérifier les logs des nouveaux services

```bash
tail -100 ~/.local/state/bigdata/redpanda-producer.log
tail -100 ~/.local/state/bigdata/arroyo-cluster.log
tail -100 ~/.local/state/bigdata/spark-redpanda-stream.log
```

---

## Docsify n'affiche pas la derniere version

Mettre à jour :

```bash
cp ~/BigData/README.md ~/BigData/docs/README.md
```

Puis utiliser :

```text
Ctrl + F5
```

dans le navigateur.

---


---

<a id="redpanda"></a>
# 20. Redpanda, Arroyo et streaming temps réel

La branche temps réel du projet repose désormais sur **Redpanda + Arroyo + Spark Structured Streaming**. Le broker Kafka externe est accessible sur `127.0.0.1:19092`.

Les topics principaux validés sont :

```text
opencode.logs.arroyo2
opencode.processed.arroyo2
```

Le choix des topics suffixés `.arroyo2` vient du fait qu'ils ont été créés explicitement via le listener externe `127.0.0.1:19092`, qui est aussi celui utilisé par Arroyo et Spark.

<a id="streaming-temps-reel"></a>
## Chaîne temps réel complète

```text
OpenCode / logs
      ↓
redpanda_producer.py
      ↓
Redpanda : opencode.logs.arroyo2
      ↓
Arroyo (parallelism = 3)
      ├──────────────→ RustFS / Parquet
      │                s3://opencode-data/arroyo/processed/
      │
      └──────────────→ Redpanda : opencode.processed.arroyo2
                               ↓
                    Spark Structured Streaming 3.5.9
                               ↓
                     Apache Iceberg
                     rustfs.opencode.logs_stream
                               ↓
                         RustFS / S3
```

Arroyo est lancé en mode **cluster local** et son interface est disponible sur :

```text
http://localhost:5115
```

La source et le sink Kafka d'Arroyo ont été validés avec un schéma JSON contenant :

```text
content
session_id
source_file
timestamp
type
```

Le pipeline Kafka validé dans Arroyo réalise le passage :

```text
opencode.logs.arroyo2
        ↓
opencode.processed.arroyo2
```

En parallèle, un sink filesystem Arroyo écrit des fichiers Parquet compressés dans :

```text
s3://opencode-data/arroyo/processed/
```

La présence des fichiers peut être vérifiée avec :

```bash
aws --profile rustfs \
  --endpoint-url http://localhost:9000 \
  s3 ls s3://opencode-data/arroyo/processed/ --recursive
```

Spark Structured Streaming utilise l'environnement :

```text
~/BigData/.venv-spark35
```

et consomme désormais :

```text
opencode.processed.arroyo2
```

pour écrire dans :

```text
rustfs.opencode.logs_stream
```

Le checkpoint Spark est stocké dans :

```text
~/.local/state/bigdata/spark-redpanda-checkpoint
```

Lors d'un changement de topic source, ce checkpoint doit être sauvegardé ou réinitialisé afin d'éviter de réutiliser des offsets associés à une ancienne source.

## Démarrage automatique

`start-all.sh` démarre maintenant la pile temps réel dans l'ordre suivant :

```text
Redpanda
   ↓
création / vérification des topics .arroyo2
   ↓
redpanda_producer.py
   ↓
Arroyo Cluster
   ↓
Spark Structured Streaming
```

Les logs principaux sont :

```text
~/.local/state/bigdata/redpanda-producer.log
~/.local/state/bigdata/arroyo-cluster.log
~/.local/state/bigdata/spark-redpanda-stream.log
```

`stop-all.sh` arrête également Spark Streaming, Arroyo Cluster, le producteur Redpanda puis Redpanda.

## Ports temps réel

| Service | Port | Adresse |
|---|---:|---|
| Console Redpanda | 8080 | `http://localhost:8080` |
| Kafka API | 19092 | `127.0.0.1:19092` |
| Schema Registry | 18081 | `http://localhost:18081` |
| Admin API Redpanda | 19644 | `http://localhost:19644` |
| Arroyo API / Console | 5115 | `http://localhost:5115` |

---

# Conclusion

Ce projet met en place un **mini Data Lake local**.

Le fonctionnement peut être résumé simplement :

```text
OpenCode produit les données.

Les scripts batch les chargent dans RustFS / S3.

Pour le temps réel, Redpanda reçoit les événements, Arroyo les traite en parallèle et les écrit à la fois dans RustFS/Parquet et dans un topic Kafka de sortie.

Spark Structured Streaming consomme ensuite le topic traité et alimente Iceberg.

Iceberg organise les données en tables.

Le warehouse conserve Parquet, metadata et snapshots.

Iceberg apporte les propriétés ACID.

Spark calcule les statistiques utiles à la restitution.

Le cache local conserve ces résultats.

Streamlit les affiche.

Docsify présente la documentation.

GitHub Actions vérifie automatiquement le projet avec la CI.
```

La CI est actuellement fonctionnelle. Le CD complet reste une évolution possible pour automatiser le redémarrage ou le déploiement du projet après validation des tests.

L'architecture mise en place reste volontairement simple :

```text
Sources
   ↓
S3
   ↓
Spark
   ↓
Transform
   ↓
Iceberg
   ↓
Warehouse
   ↓
Streamlit / BI
```

---

<a id="arroyo-streaming"></a>

# 20. Arroyo et nouvelle architecture temps réel

Le projet utilise maintenant Arroyo comme moteur de traitement streaming entre Redpanda et Spark Structured Streaming.

Le flux temps réel est désormais :

    OpenCode / logs
          ↓
    redpanda_producer.py
          ↓
    Redpanda
    opencode.logs.arroyo2
          ↓
        Arroyo
       ↙      ↘
    RustFS     Redpanda
    Parquet    opencode.processed.arroyo2
                     ↓
              Spark Structured Streaming
                     ↓
                  Iceberg
                     ↓
                  RustFS

## Redpanda

Redpanda fournit la couche de streaming compatible Kafka.

Broker Kafka :

    127.0.0.1:19092

Console Redpanda :

    http://localhost:8080

Les deux topics utilisés par le nouveau pipeline sont :

    opencode.logs.arroyo2
    opencode.processed.arroyo2

Le topic `opencode.logs.arroyo2` reçoit les événements provenant des logs du projet.

Le topic `opencode.processed.arroyo2` reçoit les événements ayant été traités par Arroyo.

## Arroyo

Arroyo est utilisé comme moteur de traitement temps réel.

Interface :

    http://localhost:5115

Le pipeline Arroyo lit :

    opencode.logs.arroyo2

et écrit vers deux destinations :

    Arroyo
      ├── RustFS / Parquet
      └── Redpanda / opencode.processed.arroyo2

Les fichiers Parquet générés par Arroyo sont stockés dans :

    s3://opencode-data/arroyo/processed/

La présence de fichiers `.parquet` dans ce dossier valide la branche Arroyo vers RustFS.

## Spark Structured Streaming

Spark Structured Streaming consomme maintenant le topic :

    opencode.processed.arroyo2

Il transforme les messages JSON puis les écrit dans Apache Iceberg.

Table cible :

    rustfs.opencode.logs_stream

Le flux est :

    opencode.processed.arroyo2
              ↓
    Spark Structured Streaming
              ↓
           Iceberg
              ↓
    rustfs.opencode.logs_stream
              ↓
           RustFS

L'environnement Python utilisé pour Spark Streaming est :

    ~/BigData/.venv-spark35

## Démarrage automatique

Le script :

    ./start-all.sh

démarre maintenant également :

- Redpanda ;
- les topics `opencode.logs.arroyo2` et `opencode.processed.arroyo2` ;
- `redpanda_producer.py` ;
- Arroyo Cluster ;
- Spark Structured Streaming ;
- la connexion Spark vers Iceberg / RustFS.

La commande principale reste :

    cd ~/BigData
    ./start-all.sh

## Arrêt automatique

Le script :

    ./stop-all.sh

arrête également :

- Spark Structured Streaming ;
- Arroyo Cluster ;
- le producteur Redpanda ;
- Redpanda.

## Logs

Les principaux fichiers de logs du streaming sont :

    ~/.local/state/bigdata/redpanda-producer.log
    ~/.local/state/bigdata/arroyo-cluster.log
    ~/.local/state/bigdata/spark-redpanda-stream.log

## Ports

| Service | Port | Adresse |
|---|---:|---|
| Docsify | 3000 | http://localhost:3000 |
| Arroyo | 5115 | http://localhost:5115 |
| Redpanda Console | 8080 | http://localhost:8080 |
| Streamlit | 8501 | http://localhost:8501 |
| RustFS API | 9000 | http://localhost:9000 |
| RustFS Console | 9001 | http://localhost:9001 |
| Schema Registry | 18081 | http://localhost:18081 |
| Kafka | 19092 | 127.0.0.1:19092 |
| Redpanda Admin API | 19644 | http://localhost:19644 |

## Architecture finale mise à jour

Le projet possède maintenant deux branches complémentaires :

    SOURCES / OpenCode
            │
       ┌────┴─────┐
       │          │
     BATCH     TEMPS RÉEL
       │          │
     RustFS     Redpanda
       │          │
    Spark       Arroyo
       │       ↙     ↘
       │   RustFS    Redpanda
       │   Parquet      │
       │                ↓
       │       Spark Structured Streaming
       │                │
       └────────┬───────┘
                ↓
              Iceberg
                ↓
         Parquet + metadata
                ↓
              RustFS
                ↓
        Cache / Streamlit

Le rôle des principaux composants est donc :

- RustFS stocke les données ;
- Redpanda transporte les événements temps réel ;
- Arroyo traite les événements en streaming ;
- Spark traite les données batch et streaming ;
- Iceberg organise les données sous forme de tables ;
- Parquet constitue le format de stockage ;
- Streamlit restitue les résultats.


<!-- HA-OFFSETS-START -->

---

# 21. Haute disponibilité Redpanda et suivi des offsets

## Cluster Redpanda haute disponibilité

La couche de streaming utilise maintenant trois brokers Redpanda.

    Broker 0 : 127.0.0.1:19092
    Broker 1 : 127.0.0.1:29092
    Broker 2 : 127.0.0.1:39092

Les clients utilisent les trois adresses comme bootstrap servers :

    127.0.0.1:19092,127.0.0.1:29092,127.0.0.1:39092

Les topics principaux sont :

    opencode.logs.arroyo2
    opencode.processed.arroyo2
    opencode.offsets.arroyo2

Les topics sont partitionnés en trois partitions et utilisent une réplication sur les trois brokers.

L'architecture logique est :

    OpenCode / Pi.dev
           |
           | livraison
           v
      Partition Leader
           |
        acks=all
       /    |    \
      v     v     v
    Broker Broker Broker
      0      1      2

Le producteur utilise `acks=all`.

Cela permet d'attendre la confirmation du cluster avant de considérer une écriture comme réussie.

La réplication permet de disposer de plusieurs copies des partitions sur les brokers.

## Partitions

Le flux principal utilise :

    opencode.logs.arroyo2

avec trois partitions :

    Partition 0
    Partition 1
    Partition 2

Arroyo peut ainsi traiter plusieurs partitions en parallèle.

Le pipeline principal utilise un parallélisme de 3.

## Arroyo

Arroyo utilise le profil Kafka :

    redpanda-ha

avec les trois brokers Redpanda.

Le flux principal est :

    opencode.logs.arroyo2
            |
            v
          Arroyo
         /      \
        v        v
     RustFS    Redpanda
     Parquet   opencode.processed.arroyo2
                    |
                    v
             Spark Structured Streaming
                    |
                    v
                 Iceberg
                    |
                    v
                 RustFS

Arroyo réalise également des opérations ETL, par exemple :

- lecture du flux ;
- filtrage des messages ;
- suppression des contenus vides ;
- nettoyage des contenus ;
- sélection des événements `opencode_log` ;
- transmission vers les sinks.

## Suivi des offsets

Un mécanisme de traçage permet de savoir jusqu'où Arroyo est arrivé dans la lecture de chaque partition.

Le topic utilisé est :

    opencode.offsets.arroyo2

Pour chaque message, le pipeline de traçage conserve notamment :

    source_partition
    source_offset
    source_topic
    timestamp

Le script :

    offset_monitor.py

compare :

    dernier offset traité par Arroyo

avec :

    dernier offset disponible dans Redpanda

Le lag est calculé ainsi :

    lag = offset Redpanda - offset Arroyo

Exemple :

    PARTITION   ARROYO   REDPANDA   LAG   ETAT
    0           1        1          0     OK
    1           0        0          0     OK
    2           0        0          0     OK

Lorsque le lag vaut zéro, Arroyo est à jour sur la partition.

Le suivi peut être lancé avec :

    cd ~/BigData
    source .venv-spark35/bin/activate
    python offset_monitor.py

Pour suivre les offsets en continu :

    watch -n 2 python offset_monitor.py

## Architecture complète temps réel

    OpenCode / Pi.dev
            |
            v
       Producteur
        acks=all
            |
            v
     Redpanda HA x3
      P0 | P1 | P2
            |
            v
          Arroyo
       ETL + offsets
        /         \
       v           v
    RustFS       Redpanda
    Parquet      processed.arroyo2
                     |
                     v
              Spark Streaming
                     |
                     v
                  Iceberg
                     |
                     v
                RustFS / S3
                     |
                     v
                 Streamlit

En parallèle :

    Redpanda
       |
       v
    Prometheus
       |
       v
     Grafana

## Démarrage

La commande principale reste :

    cd ~/BigData
    ./start-all.sh

Elle démarre notamment :

- RustFS ;
- Redpanda HA ;
- les trois brokers Kafka ;
- le producteur ;
- Arroyo Cluster ;
- Spark Structured Streaming ;
- Streamlit ;
- Docsify ;
- Prometheus et Grafana si leur fichier Compose est présent.

## Arrêt

La commande :

    ./stop-all.sh

arrête les traitements et services sans supprimer les volumes Redpanda.

Les données persistantes sont donc conservées entre deux démarrages.

## Interfaces principales

    Docsify          http://localhost:3000
    Grafana          http://localhost:3001
    Arroyo           http://localhost:5115
    Redpanda Console http://localhost:8080
    Streamlit        http://localhost:8501
    RustFS API       http://localhost:9000
    RustFS Console   http://localhost:9001
    Prometheus       http://localhost:9090

<!-- HA-OFFSETS-END -->

<!-- LLM-METRICS-START -->

---

# 21. Métriques LLM

Une couche d'observabilité LLM a été ajoutée au projet.

Le flux est :

    OpenCode / Pi.dev
            ↓
    logs locaux
            ↓
    llm_metrics_producer.py
            ↓
    Redpanda
    opencode.llm.metrics
            ↓
    Streamlit
    🧠 Métriques LLM

## Topic

Le topic utilisé est :

    opencode.llm.metrics

Il utilise :

    3 partitions
    3 replicas

Le producteur utilise les trois brokers Redpanda :

    127.0.0.1:19092
    127.0.0.1:29092
    127.0.0.1:39092

avec :

    acks=all

## Métriques collectées

Le script :

    llm_metrics_producer.py

surveille les logs dans :

    ~/BigData/logs

Il produit notamment :

    timestamp
    session_id
    source_file
    model
    temperature
    input_tokens
    output_tokens
    total_tokens
    estimated_tokens
    word_count
    char_count
    latency_ms
    token_source

## Tokens réels et estimés

Quand les informations sont réellement fournies par la source :

    input_tokens
    output_tokens
    total_tokens

alors :

    token_source = real

Si les tokens ne sont pas présents dans les logs, une estimation locale est calculée :

    estimated_tokens

et :

    token_source = estimated_only

Les tokens estimés restent donc distincts des vrais tokens.

## Température

La température est récupérée uniquement lorsqu'elle est réellement présente dans les logs.

Si elle n'est pas disponible, sa valeur reste vide.

## Longueur des réponses

Deux métriques sont calculées localement :

    word_count
    char_count

Elles permettent d'analyser la longueur des réponses indépendamment des tokens.

## Latence

Lorsque l'information est disponible :

    latency_ms

permet de mesurer le temps de génération.

## Test validé

Un événement de test a été envoyé avec :

    model          = gpt-test
    temperature    = 0.7
    input_tokens   = 150
    output_tokens  = 60
    total_tokens   = 210
    estimated_tokens = 18
    word_count     = 13
    char_count     = 71
    latency_ms     = 920
    token_source   = real

Le message a été correctement enregistré dans :

    opencode.llm.metrics

avec une partition et un offset Redpanda.

## Vérification

Consommer un message :

    docker exec redpanda-0 rpk topic consume opencode.llm.metrics -n 1

Vérifier le producteur :

    pgrep -af llm_metrics_producer.py

Consulter son log :

    cat ~/.local/state/bigdata/llm-metrics.log

## Streamlit

Une page supplémentaire est disponible :

    🧠 Métriques LLM

Le module utilisé est :

    llm_metrics_dashboard.py

Il affiche notamment :

    Output tokens réels
    Tokens estimés
    Nombre de mots
    Nombre d'événements
    Température
    Modèle
    Latence
    Dernières métriques reçues

Cette couche complète l'observabilité existante des brokers,
des offsets et du consumer lag.

<!-- LLM-METRICS-END -->

---

<a id="operaton"></a>

# 22. Operaton et Camunda Modeler (BPMN)

**Operaton** est un moteur BPMN libre, issu de Camunda 7. Il exécute des processus dessinés avec
**Camunda Modeler** et permet à une personne d'intervenir quand une étape échoue.

| Élément | Rôle |
|---|---|
| `operaton/processus/pipeline_bigdata.bpmn` | Diagramme, à ouvrir dans Camunda Modeler |
| `operaton/worker.py` | Exécute les tâches de service du diagramme |
| `operaton/deployer.py` | Déploie les diagrammes sans passer par Modeler |
| `docker-compose.operaton.yml` | Moteur Operaton (base H2 dans un volume Docker) |

## Processus

```text
Vérifier RustFS → Transformer (dbt) → Contrôler le cache → Données à jour
        └──────────── échec ────────────┘
                        ↓
        Analyser l'échec (Tasklist) → relancer ou abandonner
```

## Utilisation

```bash
./start-operaton.sh                # seul
ENABLE_OPERATON=1 ./start-all.sh   # avec le reste de la plateforme
./stop-operaton.sh
```

Interface : `http://localhost:8085/operaton/app/`. Les identifiants sont générés au premier
démarrage dans `~/.config/bigdata/operaton.env`. RustFS doit être démarré, et dbt demande
1500 Mo de RAM disponible : sinon le processus passe par « Analyser l'échec ».

## Camunda Modeler

1. Créer ou ouvrir un diagramme **Camunda 7** (les diagrammes Camunda 8 sont incompatibles).
2. Déployer avec l'URL `http://localhost:8085/engine-rest` et l'authentification **HTTP Basic**.
3. Pour une nouvelle tâche de service : implémentation **External**, un *topic*, puis une fonction
   associée à ce topic dans `TOPICS` (`operaton/worker.py`). Relancer ensuite `stop-operaton.sh`
   et `start-operaton.sh`.

Logs : `~/.local/state/bigdata/operaton-worker.log` et `docker logs bigdata-operaton`.
