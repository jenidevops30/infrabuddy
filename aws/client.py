import boto3


class AWSClients:
    """Shared regional AWS clients created from one boto3 session."""

    def __init__(self, region: str, profile: str | None = None):
        self.region = region
        self.profile = profile
        session_kwargs = {"profile_name": profile} if profile else {}
        self.session = boto3.Session(**session_kwargs)

        self.ec2 = self.session.client("ec2", region_name=region)
        self.elbv2 = self.session.client("elbv2", region_name=region)
        self.autoscaling = self.session.client("autoscaling", region_name=region)
        self.rds = self.session.client("rds", region_name=region)
        self.cloudwatch = self.session.client("cloudwatch", region_name=region)
