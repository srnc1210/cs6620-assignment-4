import aws_cdk as cdk
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as _lambda
from constructs import Construct

from stacks.storage_stack import StorageStack


class LambdaStack(cdk.Stack):
    """Lambda functions for tracking bucket size and generating bucket-size plots."""

    def __init__(
        self,
        scope: Construct,
        id: str,
        storage_stack: StorageStack,
        **kwargs,
    ):
        super().__init__(scope, id, **kwargs)

        # matplotlib layer — bundled from zip, no Docker needed
        self.matplotlib_layer = _lambda.LayerVersion(
            self,
            "MatplotlibLayer",
            code=_lambda.Code.from_asset("layers/matplotlib_layer.zip"),
            compatible_runtimes=[_lambda.Runtime.PYTHON_3_12],
            description="Matplotlib layer",
        )

        # plotting_lambda
        self.plotting_lambda = _lambda.Function(
            self,
            "PlottingLambda",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="plotting_lambda.lambda_handler",
            code=_lambda.Code.from_asset("lambda"),
            timeout=cdk.Duration.seconds(30),
            memory_size=256,
            layers=[self.matplotlib_layer],
            environment={
                "REGION": self.region,
                "BUCKET_NAME": storage_stack.bucket.bucket_name,
                "TABLE_NAME": storage_stack.size_table.table_name,
                "WINDOW_SECS": "10",
                "MPLCONFIGDIR": "/tmp",
            },
        )

        self.plotting_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=["s3:PutObject"],
                resources=[f"{storage_stack.bucket.bucket_arn}/*"],
            )
        )
        self.plotting_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=["dynamodb:Query"],
                resources=[storage_stack.size_table.table_arn, f"{storage_stack.size_table.table_arn}/index/*"],
            )
        )

        cdk.CfnOutput(self, "PlottingLambdaName", value=self.plotting_lambda.function_name)
