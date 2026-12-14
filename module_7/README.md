# Module 7 — Cloud Computing

I used boto3 to download GradCafe admissions data to SageMaker and deployed the Module 6 Flask application, worker, PostgreSQL, and RabbitMQ on EC2. I revised the notebook to import the parameterized download function from [s3_fetch.py](s3_fetch.py) and verified both paths with mocked S3.

[Private course repository](https://github.com/colejohnb/jhu-python-coursework) · [EC2 deployment guide](ec2/EC2_DEPLOYMENT.md)

## Current setup

Use IAM login `dailyWork-JC`, bucket `example-coursework-bucket` and SageMaker notebook
instance `s3-to-sagemaker-grad-cafe-pipeline` in us-east-1. The execution
role needs read access to `applicant_data.json`. Place the notebook and
s3_fetch.py together. For offline verification run
`python -m unittest test_pipeline` here with Python 3.14 and boto3.

For the Amazon Linux 2023 host, replace the example key and host. With
Docker installed, install the Compose and Buildx CLI plugins as ec2-user.

```sh
ssh -i ~/.ssh/course.pem ec2-user@EC2_PUBLIC_DNS
mkdir -p ~/.docker/cli-plugins
curl -fL "https://github.com/docker/compose/releases/download/v2.39.4/docker-compose-linux-$(uname -m)" -o ~/.docker/cli-plugins/docker-compose
case "$(uname -m)" in x86_64) arch=amd64 ;; aarch64) arch=arm64 ;; *) exit 1 ;; esac
curl -fL "https://github.com/docker/buildx/releases/download/v0.26.1/buildx-v0.26.1.linux-$arch" -o ~/.docker/cli-plugins/docker-buildx
chmod +x ~/.docker/cli-plugins/docker-compose ~/.docker/cli-plugins/docker-buildx
docker --version
docker compose version
docker buildx version
```

Install dependencies with `python -m pip install -r requirements.txt`. Run `python s3_fetch.py` or open [the notebook](grad-cafe-pipeline.ipynb) in SageMaker. Both paths write `applicant_data_SM.json` locally. The generated file is excluded from the repository.

## Deployment evidence

The original deployment used IAM user `IAM_JC`, bucket `jcole-jhu-python-m7`, and notebook instance `jhu-python-module7`. I documented the assignment’s required names in the revised setup above. These files describe the original deployment.

| Evidence | What I verified |
| --- | --- |
| IAM and account setup | [dailyWork.png](dailyWork.png) shows the original user's permissions from the root session. [mfa.png](mfa.png) documents root MFA. The submission does not include an IAM-session screenshot for the revised user name. |
| S3 and SageMaker | [grad-cafe-bucket.png](grad-cafe-bucket.png) shows the uploaded data. [liveNotebook.png](liveNotebook.png) shows the original instance. The revised notebook calls the shared helper. Its local verification used mocked S3. |
| EC2 and the running application | [ec2-instance.png](ec2-instance.png) and [ec2-security-group.png](ec2-security-group.png) show the original configuration. [ec2-compose-ps.png](ec2-compose-ps.png) shows the running services. [ec2-app.png](ec2-app.png) shows the populated dashboard. |
| Live logs, versions, and resource status | The deployment guide records the installation steps. The submitted evidence does not include actual Docker and Compose version output, a live worker completion log, or confirmation that the cloud resources were shut down. |
