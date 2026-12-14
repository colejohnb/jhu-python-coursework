# Module 7 — AWS EC2 Deployment

## 1. Overview

This project deploys the Module 6 GradCafe Admissions Analysis application
to Amazon EC2 using Docker Compose.

The application consists of four services:

1. Flask web application — provides the user interface and analysis results.
2. Python worker — processes background tasks and data updates.
3. PostgreSQL — stores admissions data and analysis results.
4. RabbitMQ — provides message queuing between application components.

Docker Compose manages the containers and their dependencies.

## 2. AWS Infrastructure

| Setting | Configuration |
|---|---|
| AWS Region | us-east-1 (Northern Virginia) |
| EC2 Instance Name | jhu-python-module7-ec2 |
| Instance Type | t3.micro |
| Operating System | Amazon Linux 2023 |
| Storage | 20 GiB gp3 |
| Public IPv4 at deployment | 203.0.113.10 |
| Security Group | launch-wizard-2 |
| Security Group ID | sg-09824699b3757dc65 |
| Application Port | 8080 |

The EC2 instance uses a security group that permits SSH access
and restricts application access to the developer's public IP address.

## 3. EC2 Security Group

The following inbound rules were configured:

| Protocol | Port | Source | Purpose |
|---|---|---|---|
| TCP | 22 | Developer IP /32 | SSH access from MacBook |
| TCP | 22 | AWS EC2 Instance Connect prefix list | Browser-based SSH |
| TCP | 8080 | Developer IP /32 | Flask web application |

The application is accessible through HTTP on port 8080.

The security group does not expose PostgreSQL or RabbitMQ
directly to the public internet.

## 4. Installing Docker

Docker was installed on the Amazon Linux 2023 instance.

```bash
sudo dnf install -y docker
sudo systemctl enable --now docker
sudo usermod -aG docker ec2-user
newgrp docker
```

Docker Compose and Docker Buildx were installed as Docker CLI plugins.

Installation was verified using:

```bash
docker --version
docker compose version
docker buildx version
docker ps
```

## 5. Retrieving the Application

The application source code was retrieved from the coursework repository:

```text
https://github.com/colejohnb/jhu-python-coursework.git
```

The public coursework repository can be cloned over HTTPS.

The repository was cloned using:

```bash
git clone https://github.com/colejohnb/jhu-python-coursework.git
```

The Module 6 application source code is located in:

```text
~/jhu-python-coursework/module_6/
```

## 6. Environment Configuration

A local `.env` file was created from the Module 6 example:

```bash
cd ~/jhu-python-coursework/module_6
cp .env.example .env
chmod 600 .env
```

The environment file contains the database and RabbitMQ
connection settings required by the application.

The `.env` file is excluded from Git to prevent credentials
from being committed to the repository.

RabbitMQ connection credentials were checked to ensure that
the username, password, and hostname in `RABBITMQ_URL`
matched the corresponding environment variables.

## 7. Docker Compose Configuration

The EC2-specific Compose configuration is stored at:

```text
module_7/ec2/docker-compose.ec2.yml
```

This configuration adapts the Module 6 Compose file for deployment
from the Module 7 directory.

The web and worker build contexts reference the existing
Module 6 source code.

The Compose configuration was validated using:

```bash
docker compose \
  -f ~/jhu-python-coursework/module_7/ec2/docker-compose.ec2.yml \
  --env-file ~/jhu-python-coursework/module_6/.env \
  config --quiet
```

## 8. Deploying the Application

The application was built and started using:

```bash
docker compose \
  -f ~/jhu-python-coursework/module_7/ec2/docker-compose.ec2.yml \
  --env-file ~/jhu-python-coursework/module_6/.env \
  up -d --build
```

The deployment builds the Flask and worker images and starts
the PostgreSQL and RabbitMQ containers.

The Compose configuration uses health checks to verify
service readiness.

Because the EC2 instance has approximately 1 GiB of RAM,
a 2 GiB swap file was also configured to provide additional
virtual memory during container initialization.

## 9. Verifying the Deployment

Container status was checked using:

```bash
docker compose \
  -f ~/jhu-python-coursework/module_7/ec2/docker-compose.ec2.yml \
  --env-file ~/jhu-python-coursework/module_6/.env \
  ps
```

The deployment successfully started all four containers:

| Service | Result |
|---|---|
| PostgreSQL | Running; healthy |
| RabbitMQ | Running; healthy |
| Python worker | Running; healthy |
| Flask web application | Running on port 8080 |

The Flask application was accessed successfully from a browser at:

```text
http://203.0.113.10:8080
```

The application displayed the GradCafe Admissions Analysis dashboard
with populated results.

## 10. Deployment Screenshots

The following screenshots are included in the Module 7 submission:

- `ec2-instance.png` — EC2 instance configuration.
- `ec2-security-group.png` — Security group inbound rules.
- `ec2-compose-ps.png` — Docker Compose container status.
- `ec2-app.png` — Flask application running on EC2.

These files are located in the parent `module_7` directory.

## 11. Resource Management

The EC2 instance and SageMaker notebook should be stopped
when not in use to limit AWS charges.

Stopping an EC2 instance does not necessarily eliminate all charges.
Attached EBS storage may continue to incur charges.

The EC2 public IPv4 address may change when the instance is
stopped and restarted unless a static Elastic IP is configured.

## 12. Conclusion

The Module 6 GradCafe application was successfully deployed
to AWS EC2 using Docker Compose.

The deployment demonstrates cloud-based application hosting,
container orchestration, database integration, message queuing,
and secure network configuration.