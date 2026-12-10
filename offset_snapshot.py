#!/usr/bin/env python3

import json
import time
import uuid

from confluent_kafka import Consumer, TopicPartition


BROKERS = (
    "127.0.0.1:19092,"
    "127.0.0.1:29092,"
    "127.0.0.1:39092"
)

SOURCE_TOPIC = "opencode.logs.arroyo2"
OFFSET_TOPIC = "opencode.offsets.arroyo2"


def consumer():
    return Consumer({
        "bootstrap.servers": BROKERS,
        "group.id": f"dashboard-offset-{uuid.uuid4()}",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
    })


def main():
    c = consumer()

    meta = c.list_topics(
        SOURCE_TOPIC,
        timeout=5
    )

    if SOURCE_TOPIC not in meta.topics:
        raise RuntimeError(
            f"Topic absent : {SOURCE_TOPIC}"
        )

    partitions = sorted(
        meta.topics[SOURCE_TOPIC].partitions.keys()
    )

    redpanda = {}

    for p in partitions:
        low = None
        high = None

        for attempt in range(3):
            try:
                low, high = c.get_watermark_offsets(
                    TopicPartition(
                        SOURCE_TOPIC,
                        p
                    ),
                    timeout=10
                )
                break

            except Exception as exc:
                if attempt == 2:
                    print(
                        f"[WARN] Watermark source partition {p}: {exc}",
                        file=__import__("sys").stderr
                    )
                else:
                    time.sleep(1)

        if low is None or high is None:
            redpanda[p] = None
        else:
            redpanda[p] = (
                high - 1
                if high > low
                else -1
            )

    c.close()

    # -----------------------------------------------------
    # Lecture du topic de traçage Arroyo
    # -----------------------------------------------------

    c = consumer()

    meta = c.list_topics(
        OFFSET_TOPIC,
        timeout=5
    )

    if OFFSET_TOPIC not in meta.topics:
        raise RuntimeError(
            f"Topic absent : {OFFSET_TOPIC}"
        )

    trace_partitions = sorted(
        meta.topics[OFFSET_TOPIC].partitions.keys()
    )

    assignments = []
    high_offsets = {}

    for p in trace_partitions:
        low = None
        high = None

        for attempt in range(3):
            try:
                low, high = c.get_watermark_offsets(
                    TopicPartition(
                        OFFSET_TOPIC,
                        p
                    ),
                    timeout=10
                )
                break

            except Exception as exc:
                if attempt == 2:
                    print(
                        f"[WARN] Watermark offset partition {p}: {exc}",
                        file=__import__("sys").stderr
                    )
                else:
                    time.sleep(1)

        if low is None or high is None:
            continue

        assignments.append(
            TopicPartition(
                OFFSET_TOPIC,
                p,
                low
            )
        )

        high_offsets[p] = high

    c.assign(assignments)

    arroyo = {
        p: -1
        for p in partitions
    }

    deadline = time.time() + 5

    while time.time() < deadline:
        positions = c.position([
            TopicPartition(
                OFFSET_TOPIC,
                p
            )
            for p in trace_partitions
        ])

        finished = True

        for pos in positions:
            if (
                pos.offset < 0
                or pos.offset < high_offsets.get(
                    pos.partition,
                    0
                )
            ):
                finished = False
                break

        if finished:
            break

        msg = c.poll(0.2)

        if msg is None:
            continue

        if msg.error():
            continue

        try:
            data = json.loads(
                msg.value().decode("utf-8")
            )

            p = int(
                data["source_partition"]
            )

            offset = int(
                data["source_offset"]
            )

            arroyo[p] = max(
                arroyo.get(p, -1),
                offset
            )

        except Exception:
            pass

    c.close()

    rows = []

    for p in partitions:
        a = arroyo.get(
            p,
            -1
        )

        r = redpanda.get(
            p
        )

        if r is None:
            lag = 0
            status = "BROKER INDISPONIBLE"

        elif r < 0:
            lag = 0
            status = "VIDE"

        elif a < 0:
            lag = r + 1
            status = "PAS ENCORE LU"

        else:
            lag = max(
                0,
                r - a
            )

            status = (
                "OK"
                if lag == 0
                else "RETARD"
            )

        rows.append({
            "Partition": p,
            "Offset Arroyo": a,
            "Offset Redpanda": r,
            "Lag": lag,
            "Etat": status,
        })

    print(
        json.dumps(
            rows,
            ensure_ascii=False
        )
    )


if __name__ == "__main__":
    main()
