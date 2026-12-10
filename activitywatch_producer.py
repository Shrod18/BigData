#!/usr/bin/env python3

import json
import signal
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote

import requests
from confluent_kafka import Producer


AW_URL = "http://127.0.0.1:5600"

BROKERS = (
    "127.0.0.1:19092,"
    "127.0.0.1:29092,"
    "127.0.0.1:39092"
)

TOPIC = "activitywatch.events"

STATE_DIR = (
    Path.home()
    / ".local"
    / "state"
    / "bigdata"
)

STATE_FILE = (
    STATE_DIR
    / "activitywatch-state.json"
)


def utc_now():
    return datetime.now(
        timezone.utc
    )


def load_state():
    if not STATE_FILE.exists():
        return {}

    try:
        return json.loads(
            STATE_FILE.read_text(
                encoding="utf-8"
            )
        )
    except Exception:
        return {}


def save_state(state):
    STATE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    STATE_FILE.write_text(
        json.dumps(
            state,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )


def get_buckets():
    response = requests.get(
        f"{AW_URL}/api/0/buckets/",
        timeout=5
    )

    response.raise_for_status()

    return response.json()


def get_events(
    bucket_id,
    start
):
    encoded = quote(
        bucket_id,
        safe=""
    )

    response = requests.get(
        f"{AW_URL}/api/0/buckets/{encoded}/events",
        params={
            "start": start,
            "limit": -1,
        },
        timeout=10
    )

    response.raise_for_status()

    return response.json()


def normalize_event(
    bucket_id,
    bucket,
    event
):
    data = (
        event.get("data")
        or {}
    )

    event_type = (
        bucket.get("type")
        or ""
    )

    result = {
        "source": "activitywatch",
        "bucket_id": bucket_id,
        "bucket_type": event_type,
        "client": bucket.get("client"),
        "hostname": bucket.get("hostname"),

        "event_id": event.get("id"),
        "timestamp": event.get("timestamp"),
        "duration": event.get("duration", 0),

        "app": data.get("app"),
        "title": data.get("title"),
        "status": data.get("status"),
        "url": data.get("url"),

        "raw_data": data,
    }

    return result


def delivery_report(
    err,
    msg
):
    if err is not None:
        print(
            f"[ACTIVITYWATCH] Erreur Kafka : {err}",
            flush=True
        )


def main():
    producer = Producer({
        "bootstrap.servers": BROKERS,
        "client.id": "bigdata-activitywatch",
        "acks": "all",
    })

    state = load_state()

    running = True

    def stop_handler(*_):
        nonlocal running
        running = False

    signal.signal(
        signal.SIGINT,
        stop_handler
    )

    signal.signal(
        signal.SIGTERM,
        stop_handler
    )

    print(
        "[ACTIVITYWATCH] Producteur actif",
        flush=True
    )

    print(
        "[ACTIVITYWATCH] API :",
        AW_URL,
        flush=True
    )

    print(
        "[ACTIVITYWATCH] Topic :",
        TOPIC,
        flush=True
    )

    while running:
        try:
            buckets = get_buckets()

            for bucket_id, bucket in buckets.items():

                # On collecte principalement les buckets utiles.
                bucket_type = (
                    bucket.get("type")
                    or ""
                )

                if bucket_type not in {
                    "currentwindow",
                    "afkstatus",
                    "web.tab.current",
                    "app.editor.activity",
                }:
                    continue

                if bucket_id in state:
                    start = state[bucket_id]
                else:
                    # Au premier lancement :
                    # seulement les 5 dernières minutes.
                    start = (
                        utc_now()
                        - timedelta(minutes=5)
                    ).isoformat()

                events = get_events(
                    bucket_id,
                    start
                )

                if not events:
                    continue

                # API ActivityWatch : événements renvoyés
                # du plus récent au plus ancien.
                events = sorted(
                    events,
                    key=lambda e: e.get(
                        "timestamp",
                        ""
                    )
                )

                latest_timestamp = None

                for event in events:

                    timestamp = event.get(
                        "timestamp"
                    )

                    if not timestamp:
                        continue

                    # Evite de republier le dernier événement.
                    if (
                        bucket_id in state
                        and timestamp <= state[bucket_id]
                    ):
                        continue

                    normalized = normalize_event(
                        bucket_id,
                        bucket,
                        event
                    )

                    producer.produce(
                        TOPIC,
                        key=bucket_id.encode(
                            "utf-8"
                        ),
                        value=json.dumps(
                            normalized,
                            ensure_ascii=False
                        ).encode(
                            "utf-8"
                        ),
                        callback=delivery_report
                    )

                    producer.poll(0)

                    latest_timestamp = timestamp

                if latest_timestamp:
                    state[bucket_id] = latest_timestamp

            save_state(state)

        except requests.RequestException as exc:
            print(
                "[ACTIVITYWATCH] API indisponible :",
                exc,
                flush=True
            )

        except Exception as exc:
            print(
                "[ACTIVITYWATCH] Erreur :",
                exc,
                flush=True
            )

        producer.poll(0)

        time.sleep(5)

    save_state(state)

    producer.flush(10)


if __name__ == "__main__":
    main()
