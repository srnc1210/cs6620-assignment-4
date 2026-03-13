import aws_cdk as cdk
from stacks.api_stack import ApiStack
from stacks.driver_stack import DriverStack
from stacks.lambda_stack import LambdaStack
from stacks.storage_stack import StorageStack

app = cdk.App()

storage = StorageStack(app, "StorageStack")
lambda_stack = LambdaStack(app, "LambdaStack", storage_stack=storage)
api_stack = ApiStack(app, "ApiStack", plotting_lambda=lambda_stack.plotting_lambda)
DriverStack(app, "DriverStack", storage_stack=storage, api_stack=api_stack)

app.synth()
