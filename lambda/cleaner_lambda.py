import json
import os

import boto3

BUCKET_NAME = os.environ["BUCKET_NAME"]
TRACKED_SUFFIX = os.environ.get("TRACKED_SUFFIX", ".txt")

s3 = boto3.client("s3")


def get_largest_tracked_object():
    paginator = s3.get_paginator("list_objects_v2")
    largest = None

    for page in paginator.paginate(Bucket=BUCKET_NAME):
        for obj in page.get("Contents", []):
            if not obj["Key"].endswith(TRACKED_SUFFIX):
                continue
            if largest is None or obj["Size"] > largest["Size"]:
                largest = obj

    return largest


def lambda_handler(event, context):
    largest = get_largest_tracked_object()

    if largest is None:
        print("No tracked objects found for cleanup.")
        return {
            "statusCode": 200,
            "body": json.dumps({"deleted": False, "reason": "no tracked objects"}),
        }

    s3.delete_object(Bucket=BUCKET_NAME, Key=largest["Key"])
    print(
        json.dumps(
            {
                "deleted": True,
                "key": largest["Key"],
                "size": largest["Size"],
            }
        )
    )

    return {
        "statusCode": 200,
        "body": json.dumps(
            {
                "deleted": True,
                "key": largest["Key"],
                "size": largest["Size"],
            }
        ),
    }
