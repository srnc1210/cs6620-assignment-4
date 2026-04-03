import json
import os
from datetime import datetime, timezone
from urllib.parse import unquote_plus

import boto3

BUCKET_NAME = os.environ["BUCKET_NAME"]
TABLE_NAME = os.environ["TABLE_NAME"]
TRACKED_SUFFIX = os.environ.get("TRACKED_SUFFIX", ".txt")

s3 = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")


def extract_s3_records(event):
    records = []

    for sqs_record in event.get("Records", []):
        body = json.loads(sqs_record["body"])
        if "Message" in body:
            body = json.loads(body["Message"])
        records.extend(body.get("Records", []))

    return records


def should_track(record):
    key = unquote_plus(record["s3"]["object"]["key"])
    return key.endswith(TRACKED_SUFFIX)


def compute_bucket_stats(bucket_name):
    total_size = 0
    object_count = 0
    paginator = s3.get_paginator("list_objects_v2")

    for page in paginator.paginate(Bucket=bucket_name):
        for obj in page.get("Contents", []):
            if not obj["Key"].endswith(TRACKED_SUFFIX):
                continue
            total_size += obj["Size"]
            object_count += 1

    return total_size, object_count


def lambda_handler(event, context):
    s3_records = [record for record in extract_s3_records(event) if should_track(record)]

    if not s3_records:
        print("No tracked S3 records found in SQS event.")
        return {"statusCode": 200, "body": json.dumps({"processed_records": 0})}

    table = dynamodb.Table(TABLE_NAME)
    results = []

    for record in s3_records:
        bucket_name = record["s3"]["bucket"]["name"]
        total_size, object_count = compute_bucket_stats(bucket_name)
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")

        table.put_item(
            Item={
                "bucket_name": bucket_name,
                "timestamp": timestamp,
                "total_size": total_size,
                "object_count": object_count,
                "record_type": "SIZE_RECORD",
            }
        )

        results.append(
            {
                "bucket_name": bucket_name,
                "timestamp": timestamp,
                "total_size": total_size,
                "object_count": object_count,
            }
        )
        print(
            f"Recorded snapshot for {bucket_name}: size={total_size}, "
            f"objects={object_count}, timestamp={timestamp}"
        )

    return {
        "statusCode": 200,
        "body": json.dumps(
            {
                "processed_records": len(results),
                "latest_snapshot": results[-1],
                "configured_bucket": BUCKET_NAME,
            }
        ),
    }
