import aws_cdk as cdk
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cloudwatch_actions
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as _lambda
from aws_cdk import aws_lambda_event_sources as lambda_event_sources
from aws_cdk import aws_logs as logs
from constructs import Construct

from stacks.storage_stack import StorageStack


class LambdaStack(cdk.Stack):
    """Lambda functions, observability, and alarm-driven cleanup."""

    def __init__(
        self,
        scope: Construct,
        id: str,
        storage_stack: StorageStack,
        **kwargs,
    ):
        super().__init__(scope, id, **kwargs)

        tracked_suffix = ".txt"
        logging_function_name = f"{self.stack_name}-logging-lambda"

        self.matplotlib_layer = _lambda.LayerVersion(
            self,
            "MatplotlibLayer",
            code=_lambda.Code.from_asset("layers/matplotlib_layer.zip"),
            compatible_runtimes=[_lambda.Runtime.PYTHON_3_12],
            description="Matplotlib layer",
        )

        self.size_tracking_lambda = _lambda.Function(
            self,
            "SizeTrackingLambda",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="size_tracking_lambda.lambda_handler",
            code=_lambda.Code.from_asset("lambda"),
            timeout=cdk.Duration.seconds(30),
            memory_size=128,
            environment={
                "BUCKET_NAME": storage_stack.bucket.bucket_name,
                "TABLE_NAME": storage_stack.size_table.table_name,
                "TRACKED_SUFFIX": tracked_suffix,
            },
        )

        storage_stack.bucket.grant_read(self.size_tracking_lambda)
        storage_stack.size_table.grant_write_data(self.size_tracking_lambda)
        storage_stack.size_tracking_queue.grant_consume_messages(
            self.size_tracking_lambda
        )
        self.size_tracking_lambda.add_event_source(
            lambda_event_sources.SqsEventSource(
                storage_stack.size_tracking_queue,
                batch_size=1,
            )
        )

        self.logging_log_group = logs.LogGroup(
            self,
            "LoggingLambdaLogGroup",
            log_group_name=f"/aws/lambda/{logging_function_name}",
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=cdk.RemovalPolicy.DESTROY,
        )

        self.logging_lambda = _lambda.Function(
            self,
            "LoggingLambda",
            function_name=logging_function_name,
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="logging_lambda.lambda_handler",
            code=_lambda.Code.from_asset("lambda"),
            timeout=cdk.Duration.seconds(30),
            memory_size=128,
            environment={
                "TRACKED_SUFFIX": tracked_suffix,
                "LOG_GROUP_NAME": self.logging_log_group.log_group_name,
            },
        )

        storage_stack.logging_queue.grant_consume_messages(self.logging_lambda)
        self.logging_lambda.add_event_source(
            lambda_event_sources.SqsEventSource(
                storage_stack.logging_queue,
                batch_size=1,
            )
        )
        self.logging_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=["logs:FilterLogEvents"],
                resources=[
                    self.logging_log_group.log_group_arn,
                    f"{self.logging_log_group.log_group_arn}:*",
                ],
            )
        )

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
                "WINDOW_SECS": "600",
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
                resources=[
                    storage_stack.size_table.table_arn,
                    f"{storage_stack.size_table.table_arn}/index/*",
                ],
            )
        )

        self.cleaner_lambda = _lambda.Function(
            self,
            "CleanerLambda",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="cleaner_lambda.lambda_handler",
            code=_lambda.Code.from_asset("lambda"),
            timeout=cdk.Duration.seconds(30),
            memory_size=128,
            environment={
                "BUCKET_NAME": storage_stack.bucket.bucket_name,
                "TRACKED_SUFFIX": tracked_suffix,
            },
        )

        self.cleaner_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=["s3:ListBucket"],
                resources=[storage_stack.bucket.bucket_arn],
            )
        )
        self.cleaner_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=["s3:DeleteObject"],
                resources=[f"{storage_stack.bucket.bucket_arn}/*"],
            )
        )

        self.size_delta_metric_filter = logs.MetricFilter(
            self,
            "SizeDeltaMetricFilter",
            log_group=self.logging_log_group,
            filter_pattern=logs.FilterPattern.literal("{ $.size_delta = * }"),
            metric_namespace="Assignment4App",
            metric_name="TotalObjectSize",
            metric_value="$.size_delta",
        )

        delta_metric = cloudwatch.Metric(
            namespace="Assignment4App",
            metric_name="TotalObjectSize",
            statistic="sum",
            period=cdk.Duration.minutes(1),
        )
        total_size_metric = cloudwatch.MathExpression(
            expression="RUNNING_SUM(m1)",
            using_metrics={"m1": delta_metric},
            period=cdk.Duration.minutes(1),
            label="Running total object size",
        )

        self.total_size_alarm = cloudwatch.Alarm(
            self,
            "TotalObjectSizeAlarm",
            metric=total_size_metric,
            threshold=20,
            evaluation_periods=1,
            datapoints_to_alarm=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            alarm_description="Triggers cleanup when cumulative object-size delta reaches at least 20 bytes.",
        )
        self.total_size_alarm.add_alarm_action(
            cloudwatch_actions.LambdaAction(self.cleaner_lambda)
        )

        cdk.CfnOutput(
            self,
            "SizeTrackingLambdaName",
            value=self.size_tracking_lambda.function_name,
        )
        cdk.CfnOutput(self, "LoggingLambdaName", value=self.logging_lambda.function_name)
        cdk.CfnOutput(self, "PlottingLambdaName", value=self.plotting_lambda.function_name)
        cdk.CfnOutput(self, "CleanerLambdaName", value=self.cleaner_lambda.function_name)
        cdk.CfnOutput(self, "LoggingLogGroupName", value=self.logging_log_group.log_group_name)
        cdk.CfnOutput(self, "AlarmName", value=self.total_size_alarm.alarm_name)
