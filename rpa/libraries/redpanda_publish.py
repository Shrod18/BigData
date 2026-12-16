"""Mot-clé Robot Framework : publier les résultats du contrôle dans Redpanda."""
import json
from datetime import datetime, timezone

from kafka import KafkaProducer
from kafka.admin import KafkaAdminClient, NewTopic


def _creer_topic(broker, topic):
    admin = KafkaAdminClient(
        bootstrap_servers=broker, request_timeout_ms=10000, bootstrap_timeout_ms=8000
    )
    try:
        if topic not in admin.list_topics():
            admin.create_topics([NewTopic(topic, num_partitions=3, replication_factor=3)])
    finally:
        admin.close()


def publier_resultats(broker, topic, resultats):
    _creer_topic(broker, topic)
    producer = KafkaProducer(
        bootstrap_servers=broker,
        request_timeout_ms=10000,
        bootstrap_timeout_ms=8000,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
    )
    horodatage = datetime.now(timezone.utc).isoformat()
    try:
        envois = [producer.send(topic, {"date": horodatage, **{k: v for k, v in r.items() if k != "joignable"}}) for r in resultats]
        for envoi in envois:
            envoi.get(timeout=10)
    finally:
        producer.close(timeout=10)
