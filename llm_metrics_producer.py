#!/usr/bin/env python3

import json
import math
import os
import re
import signal
import time

from datetime import datetime, timezone
from pathlib import Path

from confluent_kafka import Producer


BROKERS = (
    "127.0.0.1:19092,"
    "127.0.0.1:29092,"
    "127.0.0.1:39092"
)

TOPIC = "opencode.llm.metrics"

LOGS_DIR = (
    Path.home()
    / "BigData"
    / "logs"
)

STATE_DIR = (
    Path.home()
    / ".local"
    / "state"
    / "bigdata"
)

OFFSET_FILE = (
    STATE_DIR
    / "llm-metrics-offsets.json"
)


def now():
    return datetime.now(
        timezone.utc
    ).isoformat()


def load_offsets():

    if not OFFSET_FILE.exists():
        return {}

    try:
        return json.loads(
            OFFSET_FILE.read_text(
                encoding="utf-8"
            )
        )

    except Exception:
        return {}


def save_offsets(offsets):

    STATE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    OFFSET_FILE.write_text(
        json.dumps(
            offsets,
            indent=2
        ),
        encoding="utf-8"
    )


def nested_get(data, *paths):

    for path in paths:

        current = data

        try:

            for key in path.split("."):
                current = current[key]

            if current is not None:
                return current

        except (
            KeyError,
            TypeError
        ):
            pass

    return None


def as_int(value):

    if value is None:
        return None

    try:
        return int(value)

    except (
        ValueError,
        TypeError
    ):
        return None


def as_float(value):

    if value is None:
        return None

    try:
        return float(value)

    except (
        ValueError,
        TypeError
    ):
        return None


def extract_text(data, fallback):

    if not isinstance(
        data,
        dict
    ):
        return fallback

    value = nested_get(
        data,
        "content",
        "message.content",
        "response",
        "text",
        "output",
        "completion",
    )

    if isinstance(
        value,
        str
    ):
        return value

    return fallback


def parse_metric(
    raw_line,
    source_file
):

    raw_line = raw_line.strip()

    if not raw_line:
        return None

    try:
        data = json.loads(
            raw_line
        )

    except Exception:
        data = {}

    content = extract_text(
        data,
        raw_line
    )

    words = re.findall(
        r"\b[\wÀ-ÿ'-]+\b",
        content,
        flags=re.UNICODE
    )

    word_count = len(words)
    char_count = len(content)

    # Approximation volontairement séparée des vrais tokens.
    estimated_tokens = (
        math.ceil(
            char_count / 4
        )
        if char_count
        else 0
    )

    input_tokens = as_int(
        nested_get(
            data,
            "input_tokens",
            "usage.input_tokens",
            "usage.prompt_tokens",
            "prompt_tokens",
        )
    )

    output_tokens = as_int(
        nested_get(
            data,
            "output_tokens",
            "usage.output_tokens",
            "usage.completion_tokens",
            "completion_tokens",
        )
    )

    total_tokens = as_int(
        nested_get(
            data,
            "total_tokens",
            "usage.total_tokens",
        )
    )

    if (
        total_tokens is None
        and input_tokens is not None
        and output_tokens is not None
    ):
        total_tokens = (
            input_tokens
            + output_tokens
        )

    temperature = as_float(
        nested_get(
            data,
            "temperature",
            "options.temperature",
            "request.temperature",
            "params.temperature",
        )
    )

    model = nested_get(
        data,
        "model",
        "model_name",
        "request.model",
        "metadata.model",
    )

    if model is not None:
        model = str(model)

    latency_ms = as_float(
        nested_get(
            data,
            "latency_ms",
            "duration_ms",
            "elapsed_ms",
            "response_time_ms",
        )
    )

    token_source = (
        "real"
        if (
            input_tokens is not None
            or output_tokens is not None
            or total_tokens is not None
        )
        else "estimated_only"
    )

    return {
        "timestamp": now(),

        "session_id": str(
            nested_get(
                data,
                "session_id",
                "session.id",
            )
            or os.getenv(
                "OPENCODE_SESSION_ID",
                "live"
            )
        ),

        "source_file": source_file,

        "model": model,

        "temperature": temperature,

        "input_tokens": input_tokens,

        "output_tokens": output_tokens,

        "total_tokens": total_tokens,

        "estimated_tokens": estimated_tokens,

        "word_count": word_count,

        "char_count": char_count,

        "latency_ms": latency_ms,

        "token_source": token_source,
    }


def delivery(
    err,
    msg
):

    if err:
        print(
            "[LLM METRICS] Erreur :",
            err,
            flush=True
        )


def main():

    STATE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    LOGS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    producer = Producer({
        "bootstrap.servers": BROKERS,
        "client.id":
            "bigdata-llm-metrics",
        "acks": "all",
    })

    offsets = load_offsets()

    running = True

    def stop(
        *_args
    ):
        nonlocal running
        running = False

    signal.signal(
        signal.SIGINT,
        stop
    )

    signal.signal(
        signal.SIGTERM,
        stop
    )

    print(
        "[LLM METRICS] Surveillance active",
        flush=True
    )

    print(
        "[LLM METRICS] Topic :",
        TOPIC,
        flush=True
    )

    while running:

        changed = False

        for path in LOGS_DIR.rglob("*"):

            if not path.is_file():
                continue

            key = str(
                path.resolve()
            )

            try:
                size = path.stat().st_size

            except OSError:
                continue

            if key not in offsets:

                # On commence à partir des nouveaux logs.
                offsets[key] = size
                changed = True
                continue

            if size < offsets[key]:
                offsets[key] = 0

            if size == offsets[key]:
                continue

            try:

                with path.open(
                    "rb"
                ) as fh:

                    fh.seek(
                        offsets[key]
                    )

                    while running:

                        raw = fh.readline()

                        if not raw:
                            break

                        offsets[key] = fh.tell()
                        changed = True

                        line = raw.decode(
                            "utf-8",
                            errors="replace"
                        ).rstrip()

                        metric = parse_metric(
                            line,
                            path.name
                        )

                        if metric is None:
                            continue

                        producer.produce(
                            TOPIC,

                            key=metric[
                                "session_id"
                            ].encode(
                                "utf-8"
                            ),

                            value=json.dumps(
                                metric,
                                ensure_ascii=False
                            ).encode(
                                "utf-8"
                            ),

                            callback=delivery,
                        )

                        producer.poll(0)

            except OSError as exc:

                print(
                    "[LLM METRICS]",
                    path,
                    exc,
                    flush=True
                )

        if changed:
            save_offsets(
                offsets
            )

        producer.poll(0)

        time.sleep(1)

    save_offsets(
        offsets
    )

    producer.flush(10)


if __name__ == "__main__":
    main()
