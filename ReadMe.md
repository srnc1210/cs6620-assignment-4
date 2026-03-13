# Assignment 3 - CDK Assignment Pipeline

## Architecture

This project deploys 4 CDK stacks:

- `StorageStack`
  - S3 bucket for testing file upload/delete events.
  - DynamoDB table (`SizeHistoryTable`) for bucket size snapshots.
  - Size tracking lambda (`SizeTrackingLambda`) with S3 event notifications.
- `LambdaStack`
  - Matplotlib layer for plotting.
  - Plotting lambda (`PlottingLambda`) that reads recent size history and writes `plots/plot.png` back to S3.
- `ApiStack`
  - REST API Gateway (`plotting-api`) with one route:
    - `GET /plot`
  - Only `prod` stage is used for invocation.
- `DriverStack`
  - Driver lambda (`DriverLambda`) that creates/updates/deletes objects in the bucket and invokes the plotting API.

Legacy note:
- `main_stack.py` is kept in the repo as a backup only (not used by `app.py`).

## Files

- `app.py` — entrypoint that instantiates all stacks.
- `stacks/storage_stack.py` — S3 + DynamoDB + size tracking lambda.
- `stacks/lambda_stack.py` — plotting lambda and Matplotlib layer.
- `stacks/api_stack.py` — API Gateway and `/plot` method.
- `stacks/driver_stack.py` — driver lambda.
- `lambda/size_tracking_lambda.py` — recomputes and records bucket totals.
- `lambda/plotting_lambda.py` — queries history and generates plot.
- `lambda/driver_lambda.py` — performs file operations then calls plotting API.

## Prerequisites

- AWS CLI configured for your account/region.
- Python 3.12.
- AWS CDK v2 installed.

## Environment setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Deploy

```bash
cdk deploy StorageStack LambdaStack ApiStack DriverStack
# or
cdk deploy --all
```

### Notes

- If bootstrap errors appear, run `cdk bootstrap` first.
- `allow_test_invoke=False` is configured on the API method, so only the real stage endpoint is used.

## Run

1. Invoke the driver lambda using **either**:

- AWS Console:
  - Open `DriverLambda` in AWS Lambda Console
  - Click **Test** to invoke manually
- AWS CLI:

```bash 
aws lambda invoke --region $REGION_NAME --function-name $FUNCTION_NAME response.json
```

- To check the $FUNCTION_NAME:
```bash
aws lambda list-functions | grep "Driver"
```

2. Check CloudFormation resources:
   - `SizeTrackingLambda` (invoked by S3 create/delete events)
   - `PlottingLambda`
   - `DriverLambda`
   - one S3 bucket
   - one DynamoDB table (`SizeHistoryTable`)
   - one REST API (`plotting-api`)

3. Check that `s3://<bucket>/plots/plot.png` is created/updated.

## Destroy

```bash
cdk destroy StorageStack LambdaStack ApiStack DriverStack
# or
cdk destroy --all
```
