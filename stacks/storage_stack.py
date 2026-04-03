import aws_cdk as cdk
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_notifications as s3n
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sns_subscriptions as sns_subscriptions
from aws_cdk import aws_sqs as sqs
from constructs import Construct


class StorageStack(cdk.Stack):
    """Provisioned storage and fanout resources used by the app."""

    def __init__(self, scope: Construct, id: str, **kwargs):
        super().__init__(scope, id, **kwargs)

        tracked_suffix = ".txt"

        self.bucket = s3.Bucket(
            self,
            "TestBucket",
            removal_policy=cdk.RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )

        self.size_table = dynamodb.Table(
            self,
            "SizeHistoryTable",
            partition_key=dynamodb.Attribute(
                name="bucket_name",
                type=dynamodb.AttributeType.STRING,
            ),
            sort_key=dynamodb.Attribute(
                name="timestamp",
                type=dynamodb.AttributeType.STRING,
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=cdk.RemovalPolicy.DESTROY,
        )

        self.size_table.add_global_secondary_index(
            index_name="total_size-index",
            partition_key=dynamodb.Attribute(
                name="record_type",
                type=dynamodb.AttributeType.STRING,
            ),
            sort_key=dynamodb.Attribute(
                name="total_size",
                type=dynamodb.AttributeType.NUMBER,
            ),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        self.event_topic = sns.Topic(
            self,
            "S3EventTopic",
            display_name="assignment-4-s3-events",
        )

        self.size_tracking_dlq = sqs.Queue(
            self,
            "SizeTrackingDlq",
            retention_period=cdk.Duration.days(14),
        )
        self.logging_dlq = sqs.Queue(
            self,
            "LoggingDlq",
            retention_period=cdk.Duration.days(14),
        )

        self.size_tracking_queue = sqs.Queue(
            self,
            "SizeTrackingQueue",
            visibility_timeout=cdk.Duration.seconds(60),
            dead_letter_queue=sqs.DeadLetterQueue(
                queue=self.size_tracking_dlq,
                max_receive_count=3,
            ),
        )
        self.logging_queue = sqs.Queue(
            self,
            "LoggingQueue",
            visibility_timeout=cdk.Duration.seconds(60),
            dead_letter_queue=sqs.DeadLetterQueue(
                queue=self.logging_dlq,
                max_receive_count=3,
            ),
        )

        self.event_topic.add_subscription(
            sns_subscriptions.SqsSubscription(
                self.size_tracking_queue,
                raw_message_delivery=True,
            )
        )
        self.event_topic.add_subscription(
            sns_subscriptions.SqsSubscription(
                self.logging_queue,
                raw_message_delivery=True,
            )
        )

        self.bucket.add_event_notification(
            s3.EventType.OBJECT_CREATED,
            s3n.SnsDestination(self.event_topic),
            s3.NotificationKeyFilter(suffix=tracked_suffix),
        )
        self.bucket.add_event_notification(
            s3.EventType.OBJECT_REMOVED,
            s3n.SnsDestination(self.event_topic),
            s3.NotificationKeyFilter(suffix=tracked_suffix),
        )

        cdk.CfnOutput(self, "BucketName", value=self.bucket.bucket_name)
        cdk.CfnOutput(self, "TableName", value=self.size_table.table_name)
        cdk.CfnOutput(self, "EventTopicArn", value=self.event_topic.topic_arn)
        cdk.CfnOutput(
            self,
            "SizeTrackingQueueUrl",
            value=self.size_tracking_queue.queue_url,
        )
        cdk.CfnOutput(self, "LoggingQueueUrl", value=self.logging_queue.queue_url)
