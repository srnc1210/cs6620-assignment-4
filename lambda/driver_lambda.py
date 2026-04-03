import json
import os
import time

import boto3
import botocore
import urllib3

REGION = os.environ["REGION"]
BUCKET_NAME = os.environ["BUCKET_NAME"]
PLOTTING_API = os.environ["PLOTTING_API"]
SLEEP_TIME = int(os.environ["SLEEP_TIME"])
WAIT_TIMEOUT = int(os.environ.get("WAIT_TIMEOUT", "240"))
METRIC_PERIOD_SECONDS = int(os.environ.get("METRIC_PERIOD_SECONDS", "60"))
METRIC_PERIOD_BUFFER_SECONDS = int(
    os.environ.get("METRIC_PERIOD_BUFFER_SECONDS", "5")
)

s3 = boto3.client("s3", region_name=REGION)


def put_object(key, content):
    encoded = content.encode("utf-8")
    s3.put_object(Bucket=BUCKET_NAME, Key=key, Body=encoded)
    print(f"PUT {key} ({len(encoded)} bytes)")


def object_exists(key):
    try:
        s3.head_object(Bucket=BUCKET_NAME, Key=key)
        return True
    except botocore.exceptions.ClientError as exc:
        error_code = exc.response["Error"]["Code"]
        if error_code in {"404", "NoSuchKey", "NotFound"}:
            return False
        if error_code in {"403", "AccessDenied"}:
            response = s3.list_objects_v2(Bucket=BUCKET_NAME, Prefix=key, MaxKeys=1)
            return any(obj["Key"] == key for obj in response.get("Contents", []))
        raise


def wait_for_deletion(key):
    deadline = time.time() + WAIT_TIMEOUT

    while time.time() < deadline:
        if not object_exists(key):
            print(f"Observed cleaner deletion for {key}")
            return True
        time.sleep(SLEEP_TIME)

    print(f"Timed out waiting for {key} to be deleted by Cleaner")
    return False


def wait_for_next_metric_period():
    now = time.time()
    remainder = now % METRIC_PERIOD_SECONDS
    wait_seconds = (METRIC_PERIOD_SECONDS - remainder) + METRIC_PERIOD_BUFFER_SECONDS
    print(
        "Waiting "
        f"{wait_seconds:.1f} seconds for the next CloudWatch metric period boundary"
    )
    time.sleep(wait_seconds)


def invoke_plotting_api():
    http = urllib3.PoolManager()
    response = http.request("GET", PLOTTING_API)
    payload = response.data.decode("utf-8")
    print(f"Plotting API response [{response.status}]: {payload}")
    return response.status, payload


def lambda_handler(event, context):
    time.sleep(SLEEP_TIME)

    put_object("assignment1.txt", "Empty Assignment 1")
    time.sleep(SLEEP_TIME)

    put_object("assignment2.txt", "Empty Assignment 2222222222")
    first_cleanup_observed = wait_for_deletion("assignment2.txt")

    if first_cleanup_observed:
        wait_for_next_metric_period()
    else:
        time.sleep(SLEEP_TIME)

    put_object("assignment3.txt", "33")
    second_cleanup_observed = wait_for_deletion("assignment1.txt")
    time.sleep(SLEEP_TIME)

    plotting_status, plotting_body = invoke_plotting_api()

    return {
        "statusCode": 200,
        "body": json.dumps(
            {
                "message": "Driver complete",
                "first_cleanup_observed": first_cleanup_observed,
                "second_cleanup_observed": second_cleanup_observed,
                "plotting_status": plotting_status,
                "plotting_body": plotting_body,
            }
        ),
    }
