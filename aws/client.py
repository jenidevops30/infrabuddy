import boto3


class AWSClients:
    """Shared regional AWS SDK clients.

    Passing a profile is optional; omitting it preserves boto3's default
    credential-chain behavior used by existing InfraBuddy entry points.
    """

    def __init__(self, region: str, profile: str | None = None):
        self.region = region
        self.session = boto3.Session(
            profile_name=profile,
            region_name=region,
        )

        self.ec2 = self.session.client("ec2")
        self.elbv2 = self.session.client("elbv2")
        self.autoscaling = self.session.client("autoscaling")
        self.rds = self.session.client("rds")
        self.cloudwatch = self.session.client("cloudwatch")
