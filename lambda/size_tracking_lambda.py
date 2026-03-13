import os
import boto3
import json
from datetime import datetime, timezone

BUCKET_NAME = os.environ["BUCKET_NAME"]
TABLE_NAME  = os.environ["TABLE_NAME"]

s3       = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")


def compute_bucket_stats(bucket_name):
    """Return (total_size_bytes, object_count) for all objects in bucket."""
    total_size = 0
    count      = 0
    paginator  = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket_name):
        for obj in page.get("Contents", []):
            total_size += obj["Size"]
            count      += 1
    return total_size, count


def lambda_handler(event, context):
    # Guard: ensure this is a real S3 event
    if "Records" not in event or len(event["Records"]) == 0:
        print("No S3 records in event, skipping.")
        return {"statusCode": 200, "body": "No records to process."}

    bucket_name = event["Records"][0]["s3"]["bucket"]["name"]
    total_size, obj_count = compute_bucket_stats(bucket_name)

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")

    table = dynamodb.Table(TABLE_NAME)
    table.put_item(Item={
        "bucket_name":  bucket_name,
        "timestamp":    ts,
        "total_size":   total_size,
        "object_count": obj_count,
        "record_type":  "SIZE_RECORD"
    })

    print(f"Recorded: bucket={bucket_name}, size={total_size}, objects={obj_count}, ts={ts}")
    return {"statusCode": 200, "body": json.dumps({"size": total_size, "count": obj_count})}
