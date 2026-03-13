import aws_cdk as cdk
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_lambda as _lambda
from constructs import Construct


class ApiStack(cdk.Stack):
    """REST API that invokes the plotting lambda."""

    def __init__(
        self,
        scope: Construct,
        id: str,
        plotting_lambda: _lambda.Function,
        **kwargs,
    ):
        super().__init__(scope, id, **kwargs)

        self.stage_name = "prod"
        api = apigw.RestApi(
            self,
            "PlottingApi",
            rest_api_name="plotting-api",
            cloud_watch_role=False,
            deploy_options=apigw.StageOptions(stage_name=self.stage_name),
        )

        api.root.add_resource("plot").add_method(
            "GET",
            apigw.LambdaIntegration(plotting_lambda, allow_test_invoke=False),
        )

        # This is passed to the driver lambda.
        self.plotting_api_url = api.url_for_path("/plot")
        cdk.CfnOutput(self, "PlottingApiUrl", value=self.plotting_api_url)
        cdk.CfnOutput(self, "PlottingApiStage", value=self.stage_name)
