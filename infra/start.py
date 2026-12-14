import argparse
import time

import boto3

INSTANCE_NAME = "kusj-dl-01-ec2"
EDGE_STACK = "kusj-dl-01-face-edge"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default=None)
    ap.add_argument("--region", default="us-east-1")
    args = ap.parse_args()

    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    ec2 = session.client("ec2")
    cfn = session.client("cloudformation")

    reservations = ec2.describe_instances(Filters=[{"Name": "tag:Name", "Values": [INSTANCE_NAME]}])["Reservations"]
    instance = reservations[0]["Instances"][0]
    instance_id = instance["InstanceId"]
    if instance["State"]["Name"] != "running":
        print(f"{INSTANCE_NAME} 시작 중...")
        ec2.start_instances(InstanceIds=[instance_id])
        ec2.get_waiter("instance_running").wait(InstanceIds=[instance_id])
    domain = ""
    while not domain:
        domain = ec2.describe_instances(InstanceIds=[instance_id])["Reservations"][0]["Instances"][0].get("PublicDnsName", "")
        if not domain:
            time.sleep(3)

    stack = cfn.describe_stacks(StackName=EDGE_STACK)["Stacks"][0]
    current = next(p["ParameterValue"] for p in stack["Parameters"] if p["ParameterKey"] == "OriginDomain")
    url = next(o["OutputValue"] for o in stack["Outputs"] if o["OutputKey"] == "Url")
    if current == domain:
        print(f"원본 주소가 그대로입니다: {domain}")
    else:
        print(f"원본 주소 변경: {current} -> {domain}")
        params = [{"ParameterKey": p["ParameterKey"], "UsePreviousValue": True} for p in stack["Parameters"] if p["ParameterKey"] != "OriginDomain"]
        cfn.update_stack(
            StackName=EDGE_STACK,
            UsePreviousTemplate=True,
            Parameters=params + [{"ParameterKey": "OriginDomain", "ParameterValue": domain}],
        )
        cfn.get_waiter("stack_update_complete").wait(StackName=EDGE_STACK, WaiterConfig={"Delay": 15, "MaxAttempts": 80})
    print(f"접속 주소: {url}")


if __name__ == "__main__":
    main()
