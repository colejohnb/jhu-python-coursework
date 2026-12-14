"""Retrieve a GradCafe JSON file with the configured AWS identity."""

import boto3


def download_applicant_data(bucket="example-coursework-bucket", key="applicant_data.json",
                            destination="applicant_data_SM.json", region="us-east-1"):
    """Download one object and return its local filename."""
    client = boto3.client("s3", region_name=region)
    client.download_file(bucket, key, str(destination))
    return destination


if __name__ == "__main__":
    print("Downloaded", download_applicant_data())
