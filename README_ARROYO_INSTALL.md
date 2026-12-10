# Intégration Arroyo dans le projet BigData

## Architecture mise en place

```text
OpenCode
   ↓
redpanda_producer.py
   ↓
Redpanda : opencode.logs
3 partitions + offsets
   ↓
Arroyo (parallelism = 3)
filtre / tri
   ├──────────────→ RustFS
   │                arroyo/processed/*.parquet
   │
   └──────────────→ Redpanda : opencode.processed
                        ↓
                  Spark / Iceberg
                  (bascule après validation)

Supervision :
- Streamlit : port 8501
- Prometheus : port 9090
- Grafana : port 3001
- Arroyo run API/UI : port 5115
```

## Installation

```bash
cd ~/BigData
chmod +x install_arroyo_bigdata.sh
./install_arroyo_bigdata.sh
```

## Préparer les topics

Cette commande fait passer `opencode.logs` à 3 partitions si nécessaire.
Une augmentation de partitions n'est pas réversible simplement.

```bash
./prepare-arroyo-topics.sh
```

## Démarrer Arroyo

```bash
./start-arroyo.sh
./status-arroyo.sh
```

## Tester

```bash
./test-arroyo-e2e.sh
```

## Grafana / Prometheus

```bash
./start-observability.sh
./status-observability.sh
```

Adresses :

- Arroyo : http://localhost:5115
- Streamlit : http://localhost:8501
- Prometheus : http://localhost:9090
- Grafana : http://localhost:3001

Grafana utilise `admin / admin` au premier lancement.

## Arrêt

```bash
./stop-arroyo.sh
./stop-observability.sh
```

## Important

Le pipeline Spark existant n'est pas modifié par ce pack.
Il continue donc à lire `opencode.logs` et à écrire dans
`rustfs.opencode.logs_stream`.

Une fois le test Arroyo validé, l'étape suivante consiste à faire lire
`opencode.processed` par Spark avec un checkpoint séparé. Cela évite de
casser le flux Iceberg actuel pendant l'installation d'Arroyo.
