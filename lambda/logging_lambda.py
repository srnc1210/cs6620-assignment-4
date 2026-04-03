import json
import os
from urllib.parse import unquote_plus

import boto3

TRACKED_SUFFIX = os.environ.get("TRACKED_SUFFIX", ".txt")
LOG_GROUP_NAME = os.environ.get("LOG_GROUP_NAME") or os.environ.get(
    "AWS_LAMBDA_LOG_GROUP_NAME",
    "",
)

logs_client = boto3.client("logs")


def extract_s3_records(event):
    records = []

    for sqs_record in event.get("Records", []):
        body = json.loads(sqs_record["body"])
        if "Message" in body:
            body = json.loads(body["Message"])
        records.extend(body.get("Records", []))

    return records


def lookup_latest_positive_size(object_name):
    next_token = None
    seen_tokens = set()

    while True:
        params = {
            "logGroupName": LOG_GROUP_NAME,
            "filterPattern": object_name,
            "limit": 50,
        }
        if next_token:
            params["nextToken"] = next_token

        response = logs_client.filter_log_events(**params)
        candidate_events = sorted(
            response.get("events", []),
            key=lambda event: event["timestamp"],
            reverse=True,
        )

        for event in candidate_events:
            try:
                payload = json.loads(event["message"])
            except json.JSONDecodeError:
                continue

            if payload.get("object_name") != object_name:
                continue

            size_delta = payload.get("size_delta")
            if isinstance(size_delta, int) and size_delta > 0:
                return size_delta

        next_token = response.get("nextToken")
        if not next_token or next_token in seen_tokens:
            return 0
        seen_tokens.add(next_token)


def build_log_payload(record):
    object_key = unquote_plus(record["s3"]["object"]["key"])
    if not object_key.endswith(TRACKED_SUFFIX):
        return None

    object_name = object_key.rsplit("/", 1)[-1]
    event_name = record["eventName"]

    if event_name.startswith("ObjectCreated"):
        size_delta = int(record["s3"]["object"].get("size", 0))
    elif event_name.startswith("ObjectRemoved"):
        size_delta = -int(lookup_latest_positive_size(object_name))
    else:
        return None

    return {"object_name": object_name, "size_delta": size_delta}


def lambda_handler(event, context):
    payloads = []

    for record in extract_s3_records(event):
        payload = build_log_payload(record)
        if payload is None:
            continue
        payloads.append(payload)
        print(json.dumps(payload))

    return {
        "statusCode": 200,
        "body": json.dumps({"processed_records": len(payloads)}),
    }
