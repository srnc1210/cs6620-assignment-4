import os
import json
import time
import boto3
import urllib3

REGION       = os.environ["REGION"]
BUCKET_NAME  = os.environ["BUCKET_NAME"]
PLOTTING_API = os.environ["PLOTTING_API"]   # API Gateway URL for plotting_lambda
SLEEP_TIME   = int(os.environ["SLEEP_TIME"])  # Time to sleep between operations (in seconds)

s3 = boto3.client("s3", region_name=REGION)


def put_object(key, content):
    s3.put_object(Bucket=BUCKET_NAME, Key=key, Body=content.encode())
    print(f"PUT  {key}  ({len(content.encode())} bytes)")


def delete_object(key):
    s3.delete_object(Bucket=BUCKET_NAME, Key=key)
    print(f"DEL  {key}")


def lambda_handler(event, context):
    time.sleep(SLEEP_TIME)
    
    # 1. Create assignment1.txt  (19 bytes)
    put_object("uploads/assignment1.txt", "Empty Assignment 1")
    time.sleep(SLEEP_TIME)

    # 2. Update assignment1.txt  (28 bytes)
    put_object("uploads/assignment1.txt", "Empty Assignment 2222222222")
    time.sleep(SLEEP_TIME)

    # 3. Delete assignment1.txt
    delete_object("uploads/assignment1.txt")
    time.sleep(SLEEP_TIME)

    # 4. Create assignment2.txt  (2 bytes)
    put_object("uploads/assignment2.txt", "33")
    time.sleep(SLEEP_TIME)

    # 5. Call the plotting lambda REST API
    http = urllib3.PoolManager()
    resp = http.request("GET", PLOTTING_API)
    print(f"Plotting API response [{resp.status}]: {resp.data.decode()}")

    return {
        "statusCode": 200,
        "body": json.dumps({"message": "Driver complete"}),
    }
