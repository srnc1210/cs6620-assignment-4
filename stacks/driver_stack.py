import aws_cdk as cdk
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as _lambda
from constructs import Construct

from stacks.api_stack import ApiStack
from stacks.storage_stack import StorageStack


class DriverStack(cdk.Stack):
    """Driver lambda for running the Assignment 4 upload-and-cleanup flow."""

    def __init__(
        self,
        scope: Construct,
        id: str,
        storage_stack: StorageStack,
        api_stack: ApiStack,
        **kwargs,
    ):
        super().__init__(scope, id, **kwargs)

        driver_lambda = _lambda.Function(
            self,
            "DriverLambda",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="driver_lambda.lambda_handler",
            code=_lambda.Code.from_asset("lambda"),
            timeout=cdk.Duration.minutes(10),
            memory_size=128,
            environment={
                "REGION": self.region,
                "BUCKET_NAME": storage_stack.bucket.bucket_name,
                "SLEEP_TIME": "10",
                "WAIT_TIMEOUT": "240",
                "PLOTTING_API": api_stack.plotting_api_url,
                "PLOTTING_API_STAGE": api_stack.stage_name,
            },
        )

        driver_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=["s3:ListBucket"],
                resources=[storage_stack.bucket.bucket_arn],
            )
        )

        driver_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=["s3:PutObject", "s3:GetObject"],
                resources=[f"{storage_stack.bucket.bucket_arn}/*"],
            )
        )

        cdk.CfnOutput(self, "DriverLambdaName", value=driver_lambda.function_name)
