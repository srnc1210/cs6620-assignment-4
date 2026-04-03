import os
os.environ["MPLCONFIGDIR"] = "/tmp"

import io
import json
import boto3
import matplotlib.pyplot as plt
from datetime import datetime, timezone, timedelta
from boto3.dynamodb.conditions import Key

REGION      = os.environ["REGION"]
BUCKET_NAME = os.environ["BUCKET_NAME"]
TABLE_NAME  = os.environ["TABLE_NAME"]
WINDOW_SECS = int(os.environ.get("WINDOW_SECS", 600))
PLOT_KEY    = "plots/plot.png"

s3       = boto3.client("s3",         region_name=REGION)
dynamodb = boto3.resource("dynamodb", region_name=REGION)


def query_recent(table, bucket_name):
    """Query items for bucket_name in the last WINDOW_SECS seconds."""
    since = (datetime.now(timezone.utc) - timedelta(seconds=WINDOW_SECS)
             ).strftime("%Y-%m-%dT%H:%M:%S.%f")
    resp = table.query(
        KeyConditionExpression=(
            Key("bucket_name").eq(bucket_name) &
            Key("timestamp").gte(since)
        )
    )
    return sorted(resp.get("Items", []), key=lambda x: x["timestamp"])


def get_historical_max(table):
    """Query GSI to get the maximum total_size across ALL buckets."""
    resp = table.query(
        IndexName="total_size-index",
        KeyConditionExpression=Key("record_type").eq("SIZE_RECORD"),
        ScanIndexForward=False,  # descending order — largest size first
        Limit=1,                 # we only need the single largest record
        ProjectionExpression="total_size",
    )
    items = resp.get("Items", [])
    return int(items[0]["total_size"]) if items else 0


def lambda_handler(event, context):
    table    = dynamodb.Table(TABLE_NAME)
    items    = query_recent(table, BUCKET_NAME)
    hist_max = get_historical_max(table)

    timestamps = [datetime.strptime(i["timestamp"], "%Y-%m-%dT%H:%M:%S.%f") for i in items]
    sizes      = [int(i["total_size"]) for i in items]

    # Plot
    fig, ax = plt.subplots(figsize=(8, 4))

    if timestamps:
        ax.plot(timestamps, sizes, marker="o", label="Bucket size")
    else:
        ax.text(0.5, 0.5, "No data available", transform=ax.transAxes, ha="center")

    ax.axhline(y=hist_max, color="gray", linestyle="--", label="Historical high")
    ax.set_xlabel("Timestamp (UTC)")
    ax.set_ylabel("Size (bytes)")
    ax.set_title(f"S3 Bucket Size - {BUCKET_NAME}")
    ax.legend()
    plt.xticks(rotation=30, ha="right")
    plt.tight_layout()

    # Save plot to S3 under plots/ prefix
    buf = io.BytesIO()
    plt.savefig(buf, format="png")
    buf.seek(0)
    plt.close(fig)

    s3.put_object(Bucket=BUCKET_NAME, Key=PLOT_KEY, Body=buf.read(), ContentType="image/png")
    print(f"Plot saved to s3://{BUCKET_NAME}/{PLOT_KEY}")

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({"message": "Plot generated", "location": f"s3://{BUCKET_NAME}/{PLOT_KEY}"}),
    }
