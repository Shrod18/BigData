#!/usr/bin/env python3

import json
import uuid

from confluent_kafka import Consumer, TopicPartition


BROKERS = (
    "127.0.0.1:19092,"
    "127.0.0.1:29092,"
    "127.0.0.1:39092"
)

SOURCE_TOPIC = "opencode.logs.arroyo2"
OFFSET_TOPIC = "opencode.offsets.arroyo2"


def make_consumer():
    return Consumer({
        "bootstrap.servers": BROKERS,
        "group.id": f"offset-monitor-{uuid.uuid4()}",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
    })


# ==========================================================
# 1. OFFSETS DISPONIBLES DANS LE TOPIC SOURCE
# ==========================================================

consumer = make_consumer()

metadata = consumer.list_topics(SOURCE_TOPIC, timeout=10)

source_partitions = sorted(
    metadata.topics[SOURCE_TOPIC].partitions.keys()
)

redpanda_offsets = {}

for partition in source_partitions:

    tp = TopicPartition(
        SOURCE_TOPIC,
        partition
    )

    low, high = consumer.get_watermark_offsets(
        tp,
        timeout=10
    )

    # high = prochain offset qui sera écrit
    # dernier offset actuellement disponible = high - 1

    redpanda_offsets[partition] = {
        "low": low,
        "high": high,
        "last": high - 1 if high > low else -1,
    }

consumer.close()


# ==========================================================
# 2. DERNIER OFFSET TRAITE PAR ARROYO
# ==========================================================

consumer = make_consumer()

metadata = consumer.list_topics(
    OFFSET_TOPIC,
    timeout=10
)

trace_partitions = sorted(
    metadata.topics[OFFSET_TOPIC].partitions.keys()
)

assignments = []

trace_high_watermarks = {}

for partition in trace_partitions:

    tp = TopicPartition(
        OFFSET_TOPIC,
        partition,
        0
    )

    assignments.append(tp)

    low, high = consumer.get_watermark_offsets(
        TopicPartition(
            OFFSET_TOPIC,
            partition
        ),
        timeout=10
    )

    trace_high_watermarks[partition] = high


consumer.assign(assignments)


arroyo_offsets = {
    p: -1
    for p in source_partitions
}

finished = set()

while len(finished) < len(trace_partitions):

    msg = consumer.poll(1.0)

    if msg is None:

        positions = consumer.position([
            TopicPartition(
                OFFSET_TOPIC,
                p
            )
            for p in trace_partitions
        ])

        for pos in positions:

            if pos.offset >= trace_high_watermarks[pos.partition]:
                finished.add(pos.partition)

        continue

    if msg.error():
        continue

    try:

        data = json.loads(
            msg.value().decode("utf-8")
        )

        partition = int(
            data["source_partition"]
        )

        offset = int(
            data["source_offset"]
        )

        previous = arroyo_offsets.get(
            partition,
            -1
        )

        if offset > previous:
            arroyo_offsets[partition] = offset

    except Exception:
        pass


consumer.close()


# ==========================================================
# 3. AFFICHAGE
# ==========================================================

print()
print("=" * 73)
print(" SUIVI DES OFFSETS REDPANDA -> ARROYO")
print("=" * 73)

print(
    f"{'PARTITION':<12}"
    f"{'ARROYO':<15}"
    f"{'REDPANDA':<15}"
    f"{'LAG':<12}"
    f"{'ETAT'}"
)

print("-" * 73)


total_lag = 0

for partition in source_partitions:

    arroyo = arroyo_offsets.get(
        partition,
        -1
    )

    redpanda = redpanda_offsets[
        partition
    ]["last"]

    if redpanda < 0:
        lag = 0
        status = "VIDE"

    elif arroyo < 0:
        lag = redpanda + 1
        status = "⚠ PAS ENCORE LU"

    else:

        lag = max(
            0,
            redpanda - arroyo
        )

        status = (
            "✅ OK"
            if lag == 0
            else "🟠 RETARD"
        )

    total_lag += lag

    print(
        f"{partition:<12}"
        f"{arroyo:<15}"
        f"{redpanda:<15}"
        f"{lag:<12}"
        f"{status}"
    )


print("-" * 73)

if total_lag == 0:

    print(
        "✅ Arroyo est à jour sur toutes les partitions."
    )

else:

    print(
        f"🟠 Retard total : "
        f"{total_lag} message(s)"
    )

print("=" * 73)
print()
