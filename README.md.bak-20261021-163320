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
- documentation avec Docsify ;
- assistance au développement avec OpenCode et Pi.dev.

Le projet possède maintenant deux chemins complémentaires : un flux **batch** et un flux **temps réel**.

```text
                         OpenCode / sources
                                │
                 ┌──────────────┴──────────────┐
                 │                             │
              BATCH                        TEMPS RÉEL
                 │                             │
      scripts de synchronisation            Redpanda
                 │                             │
              RustFS / S3          Spark Structured Streaming
                 │                             │
             Spark Batch                       │
                 └──────────────┬──────────────┘
                                ↓
                         Apache Iceberg
                                ↓
                 Parquet + Metadata + Snapshots
                                ↓
                             RustFS
                                ↓
                         Cache / Streamlit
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

OpenCode est utilisé comme **assistant de développement** dans le projet.

Il peut notamment :

- lire les fichiers du projet ;
- créer ou modifier du code ;
- expliquer le fonctionnement d'un script ;
- lancer des commandes ;
- aider à corriger des erreurs ;
- produire des fichiers et des logs de sessions.

Dans cette architecture, OpenCode a donc **deux rôles** :

```text
OpenCode
   ├── outil de développement
   └── source de données via ses logs
```

Les logs OpenCode sont conservés localement dans :

```text
~/BigData/logs/
```

Ils peuvent ensuite être synchronisés dans RustFS :

```text
s3://opencode-data/logs/
```

Ces logs deviennent ainsi une vraie source de données exploitable par le projet pour :

- compter les sessions et les événements ;
- analyser l'activité ;
- rechercher dans les contenus ;
- alimenter les traitements Spark / Iceberg ;
- produire des indicateurs dans Streamlit.

OpenCode peut utiliser un fournisseur de modèles IA externe. Les identifiants et clés API ne doivent jamais être enregistrés dans le dépôt GitHub ni dans la documentation.

---

<a id="pi-dev"></a>

## Pi.dev

Pi.dev est un **agent IA de développement utilisable directement depuis le terminal**.

Il est lancé depuis le dossier du projet :

```bash
cd ~/BigData
pi
```

Pi.dev peut notamment :

- lire les fichiers présents dans `~/BigData` ;
- expliquer le code ;
- modifier des fichiers ;
- exécuter des commandes ;
- aider à diagnostiquer et corriger une erreur ;
- suivre des consignes propres au projet.

Pi.dev se place donc au niveau des **outils de développement** et non dans le pipeline Big Data.

```text
        OpenCode          Pi.dev
            \             /
             \           /
                ~/BigData
                    │
                 AGENTS.md
```

Il ne remplace pas Spark, Redpanda, RustFS ou Iceberg et ne transporte pas les données du pipeline.

---

<a id="agents-md"></a>

## AGENTS.md

Le fichier :

```text
~/BigData/AGENTS.md
```

contient les **instructions destinées aux agents IA de développement** qui travaillent sur le projet.

On peut le voir comme le règlement du projet :

```text
AGENTS.md = les consignes
Pi.dev / agents IA = les outils qui les appliquent
```

Il peut par exemple préciser :

- les versions à utiliser ;
- les commandes recommandées ;
- la structure du projet ;
- les fichiers à ne pas modifier sans précaution ;
- les conventions de développement ;
- les comportements à éviter.

`AGENTS.md` ne fait pas partie du flux Big Data. Si ce fichier est absent, RustFS, Spark, Redpanda, Iceberg et Streamlit peuvent continuer à fonctionner.


## Dossier BigData

Le dossier principal du projet est :

```bash
~/BigData
```

Il regroupe les scripts, la configuration, le dashboard et la documentation.

Structure simplifiée :

```text
BigData/
├── AGENTS.md
├── README.md
├── dashboard.py
├── agents_dashboard.py
├── opencode_dashboard.py
├── pi_live_dashboard.py
├── pi_stats_reader.py
├── opencode_pi_benchmark.py
├── agent_comparison_stats.py
├── spark_iceberg.py
├── spark_dashboard_export.py
├── rustfs_dashboard_export.py
├── sync-opencode-log.sh
├── sync-opencode-s3.sh
├── docker-compose.yml
├── docker-compose.redpanda.yml
├── redpanda_producer.py
├── spark_redpanda_stream.py
├── start-redpanda.sh
├── stop-redpanda.sh
├── status-redpanda.sh
├── send-redpanda-test.sh
├── test-redpanda-e2e.sh
├── start-all.sh
├── stop-all.sh
├── status-all.sh
├── logs/
├── docs/
│   ├── index.html
│   ├── README.md
│   ├── _sidebar.md
│   └── .nojekyll
├── .venv/
└── .venv-spark35/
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

## Redpanda

Redpanda ajoute au projet une couche de **messagerie événementielle compatible Kafka**. Il sert à recevoir des événements en continu avant leur traitement par Spark Structured Streaming.

Le topic utilisé est :

```text
opencode.logs
```

Les composants principaux sont :

```text
redpanda_producer.py
spark_redpanda_stream.py
docker-compose.redpanda.yml
start-redpanda.sh
stop-redpanda.sh
status-redpanda.sh
send-redpanda-test.sh
test-redpanda-e2e.sh
```

La console Redpanda est disponible sur :

```text
http://localhost:8080
```

L'API Kafka est exposée sur :

```text
localhost:19092
```

<a id="streaming-temps-reel"></a>
### Streaming temps réel

Le flux temps réel est :

```text
OpenCode / événements
        ↓
     Redpanda
        ↓
Spark Structured Streaming 3.5.9
        ↓
   Apache Iceberg
        ↓
rustfs.opencode.logs_stream
        ↓
Parquet + metadata + snapshots
        ↓
     RustFS / S3
```

Spark Structured Streaming utilise l'environnement :

```text
~/BigData/.venv-spark35
```

Les données de la table sont stockées sous :

```text
s3://opencode-data/spark-warehouse/opencode/logs_stream/
```

Redpanda est intégré aux scripts généraux du projet :

```bash
./start-all.sh
./status-all.sh
./stop-all.sh
```

Pour envoyer un message de test :

```bash
./send-redpanda-test.sh
```

Pour vérifier le flux complet **Redpanda → Spark → Iceberg → RustFS** :

```bash
./test-redpanda-e2e.sh
```

Le dashboard Streamlit contient également un panneau **Redpanda / Streaming temps réel** affichant l'état du broker, du producer, de Spark Streaming, le nombre de fichiers Parquet et les derniers messages du topic.

| Service | Port | Adresse |
|---|---:|---|
| Console Redpanda | 8080 | `http://localhost:8080` |
| Kafka API | 19092 | `localhost:19092` |
| Schema Registry | 18081 | `http://localhost:18081` |
| Admin API | 19644 | `http://localhost:19644` |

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

Deux usages coexistent :

- **Spark Batch** est lancé à la demande pour les traitements et les actualisations Spark / Iceberg du dashboard ;
- **Spark Structured Streaming 3.5.9** reste actif lorsque Redpanda est démarré afin de traiter les événements en temps réel.

### Configuration locale

```text
master                 local[*]
Spark UI du test       http://localhost:4040
Spark UI de l'export   désactivée
shuffle.partitions     4 pour l'export du dashboard
```

Dépendances principales utilisées :

```text
org.apache.iceberg:iceberg-spark-runtime-3.5_2.12:1.11.0
org.apache.hadoop:hadoop-aws:3.3.4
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
rustfs.opencode.logs_stream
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
Table     : rustfs.opencode.logs_stream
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

CREATE TABLE IF NOT EXISTS rustfs.opencode.logs_stream (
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
FROM rustfs.opencode.logs_stream
ORDER BY timestamp DESC;
```

Historique :

```sql
SELECT committed_at, snapshot_id, operation
FROM rustfs.opencode.logs_stream.snapshots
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

Le dashboard sert principalement à la **supervision**, à l'**analyse** et à la **visualisation**.

| Page / panneau | Utilité |
|---|---|
| Vue générale | État global de l'infrastructure |
| Stockage S3 | Informations sur RustFS et les objets stockés |
| Iceberg | Données, tables et snapshots Iceberg |
| Spark | Résultats des traitements Spark |
| Agents IA | Supervision OpenCode, suivi Pi.dev et comparaison des deux agents |
| Redpanda / Streaming | État du broker, du producer, de Spark Streaming et du flux temps réel |

<a id="dashboard-opencode"></a>

## Dashboard OpenCode

La catégorie **OpenCode** a été enrichie pour devenir un véritable tableau de bord dédié à l'activité de l'agent.

Elle affiche notamment :

- l'état d'OpenCode ;
- le nombre de sessions ;
- le nombre d'événements détectés ;
- le nombre de fichiers JSON ;
- la date de la dernière activité ;
- le volume des logs locaux ;
- les logs visibles dans le cache RustFS.

Elle contient quatre onglets :

```text
📈 Activité
💬 Sessions
🔎 Explorer
🔄 Pipeline
```

### Activité

Cet onglet permet de visualiser :

- l'activité dans le temps ;
- les types d'événements ;
- les fichiers de logs les plus récents.

### Sessions

Cet onglet regroupe les événements par session et permet d'afficher :

- le nombre d'événements ;
- la première et la dernière activité ;
- le volume de contenu ;
- les fichiers associés ;
- le détail d'une session sélectionnée.

### Explorer

Cet onglet permet de rechercher directement dans les logs OpenCode et de filtrer les résultats par :

- contenu ;
- type d'événement ;
- session.

### Pipeline

Cet onglet rappelle le parcours des données OpenCode :

```text
OpenCode
   ↓
logs JSON dans ~/BigData/logs/
   ↓
sync-opencode-log.sh
   ↓
RustFS / S3
   ↓
Spark / Iceberg
   ↓
Parquet + metadata
   ↓
Streamlit
```

Le dashboard OpenCode lit les logs locaux et les fichiers de cache existants. Il ne relance pas automatiquement Spark ni un inventaire complet de RustFS à chaque changement de page, afin de garder la navigation réactive.

<a id="dashboard-agents-ia"></a>

## Dashboard Agents IA

La page **Agents IA** regroupe maintenant OpenCode et Pi.dev dans une même interface.

Le sélecteur principal propose :

```text
OpenCode
Pi.dev
Comparaison
```

Le fichier principal de cette page est :

```text
agents_dashboard.py
```

Il centralise les vues des deux agents et les modules de comparaison.

### Vue OpenCode

La vue OpenCode conserve le suivi déjà présent :

- état actif / non détecté ;
- sessions ;
- événements ;
- prompts et réponses détectés ;
- volume des logs ;
- activité récente ;
- statistiques par session ;
- recherche dans les logs ;
- rappel du pipeline OpenCode → RustFS → Spark / Iceberg → Streamlit.

L'actualisation de la partie temps réel se fait périodiquement à partir des logs locaux.

<a id="suivi-pi-dev"></a>

### Vue Pi.dev et suivi quasi temps réel

Le module :

```text
pi_live_dashboard.py
```

lit les sessions Pi.dev enregistrées dans :

```text
~/.pi/agent/sessions/
```

Seules les sessions lancées depuis :

```text
~/BigData
```

sont prises en compte.

Le suivi est basé sur les fichiers JSONL produits par Pi.dev. Le dashboard peut afficher :

- l'état de Pi.dev ;
- le provider et le modèle utilisés ;
- le nombre de prompts ;
- le nombre de réponses ;
- les appels d'outils ;
- les erreurs outils ;
- les tokens enregistrés ;
- le coût enregistré lorsqu'il existe ;
- la durée du dernier tour ;
- la durée moyenne des tours ;
- le dernier prompt ;
- la dernière réponse ;
- une timeline des événements récents.

L'actualisation automatique est réalisée toutes les quelques secondes lorsque la version de Streamlit supporte `st.fragment`.

Les clés API détectées dans les contenus sont masquées avant affichage.

Le module :

```text
pi_stats_reader.py
```

sert à lire et agréger les sessions Pi.dev pour les statistiques générales et la comparaison.

<a id="comparaison-agents"></a>

### Comparaison OpenCode / Pi.dev

La vue **Comparaison** permet de confronter les deux agents avec des indicateurs issus de leurs logs locaux et de l'historique des benchmarks.

Les statistiques comparatives disponibles comprennent notamment :

| Indicateur | OpenCode | Pi.dev |
|---|---|---|
| Sessions | oui | oui |
| Prompts | oui, selon les logs disponibles | oui |
| Réponses | oui, selon les logs disponibles | oui |
| Réponses / prompt | oui | oui |
| Activité / outils | événements et outils détectés | outils exécutés |
| Erreurs | événements d'erreur détectés | erreurs outils |
| Dernière activité | oui | oui |
| Tokens | pas toujours disponibles | oui lorsque Pi les enregistre |
| Durée moyenne d'un tour | pas toujours disponible | oui lorsque les timestamps le permettent |
| Volume des logs | oui | oui |

Le module :

```text
agent_comparison_stats.py
```

ajoute aussi des statistiques calculées à partir de l'historique des benchmarks :

- nombre de tests enregistrés ;
- nombre de tests réussis ;
- taux de réussite ;
- latence moyenne sur les tests réussis ;
- latence médiane ;
- longueur moyenne des réponses ;
- nombre de timeouts ;
- évolution des temps de réponse dans le temps.

Le but est de conserver une comparaison utile même lorsque le quota du fournisseur IA ne permet pas de lancer de nouveau benchmark.

<a id="benchmark-agents"></a>

### Benchmark même prompt / même modèle

Le benchmark est géré par :

```text
opencode_pi_benchmark.py
```

Son principe est :

```text
même contexte
+ même prompt
+ même modèle
        ↓
 ┌──────┴──────┐
 ↓             ↓
OpenCode     Pi.dev
 ↓             ↓
réponse      réponse
 └──────┬──────┘
        ↓
temps + taille + succès + évaluation
```

Le modèle configuré actuellement est :

```text
openrouter/cohere/north-mini-code:free
```

Le benchmark utilise un **modèle précis** plutôt que `openrouter/free`, car le routeur `openrouter/free` peut sélectionner un modèle différent d'une requête à l'autre.

Pour rendre la comparaison plus équitable et éviter que l'un des agents passe plusieurs minutes à explorer le projet, le dashboard prépare un **contexte commun limité** à partir des principaux fichiers du projet. Ce même contexte est envoyé aux deux agents.

Pendant le benchmark :

- OpenCode utilise une configuration dédiée ;
- OpenCode est limité à une seule étape ;
- les outils OpenCode sont désactivés ;
- Pi.dev est lancé avec `--no-tools` ;
- les deux agents reçoivent le même contexte et le même prompt ;
- les deux appels sont lancés en parallèle ;
- un timeout protège le dashboard contre un fournisseur ou un modèle qui reste bloqué.

Les résultats sont enregistrés dans :

```text
~/.local/state/bigdata/dashboard_cache/opencode_vs_pi.csv
```

L'historique peut contenir notamment :

- succès / erreur ;
- temps de réponse ;
- nombre de caractères ;
- nombre de mots ;
- nombre de lignes ;
- blocs de code ;
- réponse produite ;
- erreur éventuelle ;
- scores manuels de qualité lorsqu'ils ont été renseignés.

L'évaluation manuelle permet de noter les réponses sur des critères identiques, par exemple :

```text
Exactitude
Pertinence
Clarté
Complétude
Compréhension du projet
```

Cela évite d'utiliser un troisième modèle IA comme juge automatique.

<a id="quota-openrouter"></a>

### Détection du quota OpenRouter

Les modèles gratuits OpenRouter peuvent être soumis à une limite quotidienne.

Lorsqu'une réponse contient une erreur de type :

```text
429
free-models-per-day
X-RateLimit-Remaining: 0
```

le module `agent_comparison_stats.py` détecte que le quota gratuit est épuisé.

L'état est conservé localement dans :

```text
~/.local/state/bigdata/dashboard_cache/openrouter_quota_state.json
```

Le dashboard récupère également l'heure de réinitialisation lorsqu'elle est présente dans `X-RateLimit-Reset`.

Lorsque le quota est détecté comme épuisé :

```text
nouveau benchmark
      ↓
désactivé temporairement
      ↓
pas d'attente inutile jusqu'au timeout
```

Les statistiques et l'historique restent consultables.

La détection est volontairement basée sur les erreurs déjà enregistrées : elle n'effectue pas une nouvelle requête API uniquement pour vérifier le quota.

### OpenRouter et authentification des agents

Pi.dev et OpenCode peuvent tous les deux utiliser OpenRouter, mais ils ne chargent pas nécessairement les identifiants de la même manière.

La variable utilisée est :

```text
OPENROUTER_API_KEY
```

Une clé OpenCode et une clé OpenRouter sont deux identifiants différents. Une clé OpenCode ne doit pas être utilisée comme clé OpenRouter.

Pour le benchmark OpenCode, une configuration dédiée est utilisée :

```text
~/.local/state/bigdata/opencode_benchmark.json
```

Elle référence la clé via la variable d'environnement sans écrire la clé elle-même dans le fichier :

```json
{
  "provider": {
    "openrouter": {
      "options": {
        "apiKey": "{env:OPENROUTER_API_KEY}"
      }
    }
  }
}
```

Cette configuration a aussi l'avantage d'éviter les cas où un lancement non interactif `opencode run` connaît le provider mais n'envoie pas correctement l'en-tête d'authentification.

Les clés API ne doivent jamais être ajoutées au dépôt GitHub, au README ou aux fichiers de documentation.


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

La page OpenCode utilise également ce principe : elle lit principalement les fichiers présents dans `~/BigData/logs/` et le cache `rustfs_logs.csv`, au lieu de relancer des traitements lourds pendant la navigation.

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
| `opencode_vs_pi.csv` | Benchmark Agents IA | Historique des comparaisons OpenCode / Pi.dev |
| `openrouter_quota_state.json` | Comparaison Agents IA | État local du quota gratuit OpenRouter |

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

Le projet utilise deux environnements virtuels Python.

## Environnement principal

```text
~/BigData/.venv
```

Il contient notamment les bibliothèques utilisées par le dashboard et les traitements principaux :

```text
pyspark 3.5.9
streamlit
boto3
pandas
setuptools
```

Activation manuelle :

```bash
cd ~/BigData
source .venv/bin/activate
```

## Environnement Spark Streaming

```text
~/BigData/.venv-spark35
```

Cet environnement est dédié à la branche Redpanda / Spark Structured Streaming.

Il utilise notamment :

```text
PySpark 3.5.9
Java 17
confluent-kafka
setuptools
```

Cette séparation a été conservée afin de stabiliser le fonctionnement de Spark dans WSL et d'éviter les problèmes rencontrés avec l'ancienne configuration Spark 4.1.3.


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
- la synchronisation des logs ;
- la synchronisation des fichiers ;
- Streamlit ;
- Docsify ;
- Redpanda et sa console ;
- le producer Redpanda ;
- Spark Structured Streaming ;
- l'inventaire RustFS en arrière-plan.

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
```

Spark Batch reste utilisé à la demande. Spark Structured Streaming reste actif tant que Redpanda est démarré.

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
- les traitements Spark éventuels ;
- l'inventaire RustFS ;
- les services prévus par le script.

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

Spark Batch peut être inactif sans que cela représente une erreur.

En revanche, lorsque Redpanda est démarré, Spark Structured Streaming doit apparaître actif dans `status-all.sh`.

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

## Tester le streaming Redpanda

```bash
cd ~/BigData
./send-redpanda-test.sh
```

## Tester le flux temps réel complet

```bash
cd ~/BigData
./test-redpanda-e2e.sh
```

## Activer l'environnement Python

```bash
cd ~/BigData
source .venv/bin/activate
```

## Lancer Pi.dev dans le projet

```bash
cd ~/BigData
pi
```

## Vérifier l'authentification OpenRouter de Pi.dev

```bash
pi auth check --provider openrouter --json
```

## Lister les modèles OpenRouter connus par Pi.dev

```bash
pi --list-models openrouter
```

## Tester le modèle utilisé pour le benchmark

```bash
pi   --approve   --no-tools   --provider openrouter   --model "cohere/north-mini-code:free"   --print "Réponds uniquement : OK"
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
| Console Redpanda | 8080 | `http://localhost:8080` |
| Kafka API Redpanda | 19092 | `localhost:19092` |
| Schema Registry Redpanda | 18081 | `http://localhost:18081` |
| Admin API Redpanda | 19644 | `http://localhost:19644` |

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
# 16. Architecture finale

Les outils de développement sont séparés du pipeline Big Data :

```text
                    OUTILS DE DÉVELOPPEMENT
                         │
               ┌─────────┴─────────┐
               │                   │
            OpenCode             Pi.dev
               │                   │
               └─────────┬─────────┘
                         │
                     ~/BigData
                         ↑
                      AGENTS.md
```

Le pipeline de données est :

```text
                         SOURCES / logs
                                │
                 ┌──────────────┴──────────────┐
                 │                             │
              BATCH                        TEMPS RÉEL
                 │                             │
              RustFS                       Redpanda
                 │                             │
            Spark Batch            Spark Structured Streaming
                 │                             │
                 └──────────────┬──────────────┘
                                │
                           Apache Iceberg
                                │
                  Parquet + metadata + snapshots
                                │
                              RustFS
                                │
                       Cache / supervision
                                │
                            Streamlit
```

OpenCode est particulier : il est à la fois un outil de développement et une source de données grâce aux logs de ses sessions.

Pi.dev et `AGENTS.md` restent en dehors du pipeline de données.

Docsify reste également indépendant du traitement des données et sert à présenter la documentation.


<a id="fonctionnement-global"></a>

# 17. Fonctionnement global

Le projet possède maintenant deux chemins de données complémentaires.

## Flux batch

```text
1. OpenCode produit ou modifie des données / logs
                ↓
2. Les fichiers sont présents dans ~/BigData
                ↓
3. Les scripts de synchronisation les envoient vers RustFS
                ↓
4. RustFS les stocke dans S3
                ↓
5. Spark Batch lit et transforme les données
                ↓
6. Spark écrit les résultats dans Iceberg
                ↓
7. Iceberg organise les tables
                ↓
8. Parquet, metadata et snapshots sont stockés dans le warehouse
                ↓
9. Les exports alimentent le cache local
                ↓
10. Streamlit affiche les résultats
```

## Flux temps réel

```text
1. Un événement / log est produit
                ↓
2. Le producer l'envoie dans Redpanda
                ↓
3. Le topic opencode.logs reçoit l'événement
                ↓
4. Spark Structured Streaming le consomme
                ↓
5. Spark écrit dans rustfs.opencode.logs_stream
                ↓
6. Iceberg crée les données Parquet et les metadata
                ↓
7. RustFS conserve physiquement les fichiers
                ↓
8. Le dashboard permet de superviser le flux
```

## Outils de développement

OpenCode et Pi.dev interviennent au niveau du développement :

```text
        OpenCode             Pi.dev
            \                 /
             \               /
                ~/BigData
                    ↑
                 AGENTS.md
```

OpenCode peut en plus produire des logs utilisés comme données du projet. Pi.dev, lui, reste un outil de développement et ne fait pas partie directement du pipeline de données.

Docsify reste indépendant du flux de données :

```text
Documentation Markdown
        ↓
      Docsify
        ↓
Documentation web
```


<a id="resume-des-technologies"></a>

# 18. Resume des technologies

| Technologie | Rôle |
|---|---|
| OpenCode | Agent de développement et source de données via ses logs |
| Pi.dev | Agent IA de développement utilisé depuis le terminal |
| OpenRouter | Fournisseur / routeur de modèles IA utilisé pour les tests communs OpenCode / Pi.dev |
| `AGENTS.md` | Contient les règles et consignes destinées aux agents IA |
| `opencode_dashboard.py` | Affiche l'analyse des sessions et logs OpenCode dans Streamlit |
| `agents_dashboard.py` | Regroupe les vues OpenCode, Pi.dev et Comparaison |
| `pi_live_dashboard.py` | Suit les sessions Pi.dev quasi en temps réel |
| `pi_stats_reader.py` | Lit et agrège les statistiques des sessions Pi.dev |
| `opencode_pi_benchmark.py` | Lance le benchmark même prompt / même modèle |
| `agent_comparison_stats.py` | Compare les statistiques et détecte le quota OpenRouter |
| Docker | Exécute RustFS dans un conteneur |
| Docker Compose | Configure et démarre RustFS |
| RustFS | Stocke les données via S3 |
| AWS CLI | Communique avec RustFS |
| Scripts de synchronisation | Chargent les fichiers dans S3 |
| Apache Spark | Lit, transforme et analyse les données |
| Redpanda | Transporte les événements en temps réel via une API compatible Kafka |
| Spark Structured Streaming | Consomme les événements Redpanda et les écrit en continu dans Iceberg |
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
Table     : rustfs.opencode.logs_stream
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

## Pi.dev renvoie `FreeTierError` avec une clé OpenCode

Le free tier OpenCode est réservé à l'utilisation depuis OpenCode.

Une erreur du type :

```text
403 FreeTierError
OpenCode's free tier can only be used from within OpenCode
```

signifie qu'il faut utiliser un autre provider pour Pi.dev, par exemple OpenRouter.

---

## OpenRouter renvoie `429 free-models-per-day`

Une erreur :

```text
429
free-models-per-day
X-RateLimit-Remaining: 0
```

signifie que le quota quotidien de modèles gratuits est épuisé.

Le dashboard Agents IA détecte cet état à partir de l'historique et désactive temporairement le benchmark pour éviter d'attendre un timeout inutile.

Le fichier d'état local est :

```text
~/.local/state/bigdata/dashboard_cache/openrouter_quota_state.json
```

---

## OpenCode renvoie `Missing Authentication header`

Si Pi.dev fonctionne avec OpenRouter mais qu'OpenCode renvoie :

```text
401
Missing Authentication header
```

vérifier d'abord :

```bash
opencode auth list
```

Puis vérifier que :

```text
OPENROUTER_API_KEY
```

est bien disponible dans l'environnement du processus Streamlit.

Pour le benchmark, la configuration dédiée :

```text
~/.local/state/bigdata/opencode_benchmark.json
```

doit référencer la clé de cette façon :

```text
{env:OPENROUTER_API_KEY}
```

La valeur réelle de la clé ne doit pas être écrite dans le fichier.

---

## Le benchmark OpenCode dépasse le délai

Un modèle gratuit peut répondre rapidement à un prompt simple mais devenir beaucoup plus lent lorsqu'un agent explore de nombreux fichiers.

Le benchmark actuel limite ce comportement en :

- préparant un contexte commun ;
- désactivant les outils pour les deux agents ;
- limitant OpenCode à une seule étape ;
- exécutant OpenCode et Pi.dev en parallèle ;
- appliquant un timeout.

Si le quota OpenRouter est épuisé, le benchmark est désactivé automatiquement.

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

# Conclusion

Ce projet met en place un **mini Data Lake local** combinant traitement batch, streaming temps réel, supervision et outils d'assistance au développement.

Le fonctionnement peut être résumé simplement :

```text
OpenCode aide au développement et produit des logs.

Pi.dev aide au développement depuis le terminal et ses sessions peuvent être suivies dans le dashboard.

AGENTS.md donne les consignes aux agents IA.

Les scripts chargent les données batch dans RustFS / S3.

Redpanda transporte les événements temps réel.

Spark Batch et Spark Structured Streaming traitent les données.

Iceberg organise les données en tables.

Le warehouse conserve Parquet, metadata et snapshots.

Iceberg apporte les propriétés ACID.

Le cache local conserve les résultats utiles au dashboard.

Streamlit affiche l'état de l'infrastructure, supervise OpenCode et Pi.dev et permet de comparer les deux agents.

Docsify présente la documentation.

GitHub Actions vérifie automatiquement le projet avec la CI.
```

La CI est actuellement fonctionnelle. Le CD complet reste une évolution possible pour automatiser le redémarrage ou le déploiement du projet après validation des tests.

L'architecture sépare volontairement plusieurs responsabilités :

```text
Développement    : OpenCode + Pi.dev + AGENTS.md
Stockage         : RustFS / S3
Streaming        : Redpanda
Traitement       : Spark / PySpark
Tables           : Apache Iceberg
Format physique  : Parquet
Supervision / BI : Streamlit
Documentation    : Docsify
Qualité du code  : GitHub Actions / CI
```
