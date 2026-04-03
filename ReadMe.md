# Assignment 4 - CDK Fanout Pipeline

## Architecture

This CDK app deploys the Assignment 4 flow:

- `StorageStack`
  - S3 test bucket
  - DynamoDB table for bucket-size history
  - SNS topic for S3 event fanout
  - Two SQS queues, one for size tracking and one for logging
- `LambdaStack`
  - Size tracking lambda consuming the size-tracking SQS queue
  - Logging lambda consuming the logging SQS queue
  - CloudWatch metric filter publishing `Assignment4App / TotalObjectSize`
  - CloudWatch alarm with threshold `> 20`
  - Cleaner lambda invoked by the alarm action
  - Plotting lambda plus matplotlib layer
- `ApiStack`
  - REST API with `GET /plot`
- `DriverStack`
  - Driver lambda that uploads `assignment1.txt`, `assignment2.txt`, waits for cleanup, uploads `assignment3.txt`, waits again, then calls the plotting API

Only `.txt` object events are fanned out. That keeps `plots/plot.png` from interfering with the size alarm.

## Files

- `app.py` - CDK entrypoint
- `stacks/storage_stack.py` - S3, DynamoDB, SNS, and SQS resources
- `stacks/lambda_stack.py` - lambda functions, metric filter, and alarm
- `stacks/api_stack.py` - API Gateway for the plotting lambda
- `stacks/driver_stack.py` - driver lambda
- `lambda/size_tracking_lambda.py` - recomputes current total size from SQS-delivered S3 events
- `lambda/logging_lambda.py` - logs `{object_name, size_delta}` JSON lines
- `lambda/cleaner_lambda.py` - deletes the largest tracked object
- `lambda/plotting_lambda.py` - generates `plots/plot.png`
- `lambda/driver_lambda.py` - runs the assignment scenario

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Deploy

```bash
cdk deploy --all --require-approval never
```

If the CDK bootstrap stack is missing, run `cdk bootstrap` first.

## Run

Invoke the deployed driver lambda from the Lambda console or AWS CLI. The expected behavior is:

1. `assignment1.txt` is created.
2. `assignment2.txt` is created.
3. The alarm should trigger cleanup and remove the largest `.txt` object.
4. `assignment3.txt` is created.
5. The driver waits for the next cleanup opportunity, then calls `GET /plot`.

Because the alarm is based on CloudWatch metric `SUM`, exact timing depends on metric-period boundaries and CloudWatch delivery latency. The stack is configured to maximize the chance of seeing the intended behavior, but timing can still be slightly noisy.

## Validate

Check these resources after deployment:

- the S3 bucket
- the DynamoDB table
- the SNS topic
- the two SQS queues
- `SizeTrackingLambda`
- `LoggingLambda`
- `CleanerLambda`
- `PlottingLambda`
- `DriverLambda`
- the CloudWatch metric filter and alarm
- the API Gateway endpoint

Then inspect:

- the logging lambda log group for JSON `size_delta` records
- the metric `Assignment4App / TotalObjectSize`
- `s3://<bucket>/plots/plot.png`

## Destroy

```bash
cdk destroy --all
```
