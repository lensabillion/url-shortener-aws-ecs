import os
import time
import boto3
from datetime import datetime, timedelta, timezone

# Configuration from environment variables
SYS_ADMIN_EMAIL = os.environ["SYS_ADMIN_EMAIL"]
ASG_NAME = os.environ["ASG_NAME"]
REGION = os.environ.get("AWS_REGION", "eu-west-1")

# How many times to poll and how often
POLL_COUNT = 6
POLL_INTERVAL_SECONDS = 10


def get_cluster_cpu():
    """Query CloudWatch for the average CPU usage of the ASG over the past minute."""
    cloudwatch = boto3.client("cloudwatch", region_name=REGION)
    # TODO: call get_metric_statistics
    response = cloudwatch.get_metric_statistics(
        Namespace="AWS/EC2",
        MetricName="CPUUtilization",
        Dimensions=[
            {
                "Name": "AutoScalingGroupName",
                "Value": ASG_NAME
            },
        ],
        StartTime=datetime.now(timezone.utc) - timedelta(minutes=2),
        EndTime=datetime.now(timezone.utc),
        Period=60,
        Statistics=["Average"]
    )
    # TODO: extract average from the response
    datapoints = response["Datapoints"]
    if not datapoints:
        return 0.0  # or None, or raise — depending on how you want to handle it
    average_cpu = sum(d["Average"] for d in datapoints) / len(datapoints)
    return average_cpu


def send_email(readings, average):
    body_lines = [
        f"Cluster CPU Monitoring Report",
        f"Time: {datetime.now(timezone.utc).isoformat()}",
        f"ASG: {ASG_NAME}",
        "",
        "Individual readings (every 10s):"
    ]
    for i, value in enumerate(readings, start=1):
        body_lines.append(f"  Reading {i}: {value:.2f}%")
    body_lines.append("")
    body_lines.append(f"Average across all readings: {average:.2f}%")
    body = "\n".join(body_lines)
    
    ses = boto3.client("ses", region_name=REGION)
    ses.send_email(
        Source=SYS_ADMIN_EMAIL,
        Destination={"ToAddresses": [SYS_ADMIN_EMAIL]},
        Message={
            "Subject": {"Data": "Cluster CPU Monitoring Report"},
            "Body": {"Text": {"Data": body}},
        },
    )

def main():
    readings = []
    
    # TODO: loop POLL_COUNT times
    # TODO:   call get_cluster_cpu(), append to readings
    # TODO:   sleep POLL_INTERVAL_SECONDS (but not after the last iteration)

    # TODO: compute average of readings
    # TODO: call send_email with the average
    for i in range(POLL_COUNT):
        readings.append(get_cluster_cpu())
        if i < POLL_COUNT - 1:
            time.sleep(POLL_INTERVAL_SECONDS)
    average = sum(readings) / len(readings)
    send_email(readings, average)
    print(f"Done. Sent report to {SYS_ADMIN_EMAIL}")


if __name__ == "__main__":
    main()