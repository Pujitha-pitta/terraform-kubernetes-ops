# Terraform Kubernetes Ops Lab

[![CI](https://github.com/Pujitha-pitta/terraform-kubernetes-ops-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/Pujitha-pitta/terraform-kubernetes-ops-lab/actions/workflows/ci.yml)

**Project page:** https://pujitha-pitta.github.io/terraform-kubernetes-ops-lab/

A local observability lab for learning Terraform and Kubernetes without creating paid AWS resources. It packages a small Python API in Docker, then manages a Kubernetes namespace, Deployment, PodDisruptionBudget, and ClusterIP Service with Terraform. The API emits structured JSON logs and Prometheus metrics, so you can practice reading both.

## Stack

Python · FastAPI · Prometheus · Grafana · Helm · Docker · Docker Desktop Kubernetes · Kubernetes · Terraform · GitHub Actions

## Repository layout

| Path | What it holds |
| --- | --- |
| `app/` | FastAPI service: health, readiness, info, `/metrics`, and a deliberate `/error` endpoint |
| `tests/` | pytest suite for every endpoint, the metrics output, and the JSON request log |
| `k8s/` | Plain manifests: namespace, hardened Deployment, Service, PodDisruptionBudget |
| `terraform/local-kubernetes/` | Terraform for the local cluster (no cloud cost) |
| `terraform/` | Optional AWS track: VPC, EKS, ECR, CloudWatch dashboard (billable) |
| `monitoring/` | Prometheus scrape config and the Grafana data source and dashboard, shared by Compose and Terraform |
| `site/` | GitHub Pages project page, deployed by `.github/workflows/pages.yml` |
| `.github/workflows/ci.yml` | CI: lint, tests, Docker build + smoke test, Terraform fmt/validate, kubeconform, Trivy security scan, monitoring stack smoke test |

## Endpoints

| Path | Purpose |
| --- | --- |
| `/healthz` | Liveness: the process responds |
| `/readyz` | Readiness: returns 503 when `APP_READY=false` |
| `/info` | Service name, version, environment, pod hostname |
| `/metrics` | Prometheus metrics: `http_requests_total`, `http_request_duration_seconds`, `http_requests_in_progress`, `app_build_info` |
| `/error` | Returns 500 on purpose, for practicing log and metric investigation |

Metric labels use the route template, not the raw URL, so random paths can't create unbounded label values. The Deployment carries `prometheus.io/scrape`, `port`, and `path` annotations for annotation-based Prometheus discovery.

## Run the tests

```cmd
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
ruff check .
pytest
```

CI runs the same checks on every push and pull request, then builds the image, starts it read-only with all capabilities dropped, and smoke-tests the endpoints. It also checks `terraform fmt` and `terraform validate` for both Terraform directories and validates `k8s/` with kubeconform. A Trivy job scans the Dockerfile, manifests, and Terraform for HIGH/CRITICAL misconfigurations and the built image for fixable HIGH/CRITICAL vulnerabilities. Dependabot keeps pip, Docker, GitHub Actions, and Terraform dependencies current.

## Prerequisites

- Docker Desktop with Kubernetes enabled
- `kubectl`
- Terraform

## Run the app with Docker Compose

From the repository root:

```cmd
docker compose up --build
```

Open `http://localhost:8000/healthz`, `http://localhost:8000/readyz`, `http://localhost:8000/info`, and `http://localhost:8000/metrics`. Stop the app with `Ctrl+C`, then run `docker compose down`.

## Monitoring with Prometheus and Grafana

![Grafana dashboard for the ops demo service during a traffic test](site/assets/grafana-dashboard.png)

**Prometheus** scrapes the app's `/metrics` endpoint every 15 seconds and stores the values over time. **Grafana** reads from Prometheus and draws the **Ops Demo Service** dashboard:

| Panel | What it tells you |
| --- | --- |
| Instances reporting | How many app instances Prometheus can see |
| Requests / sec, Request rate by route | Traffic, overall and per endpoint |
| Error rate (5xx), Responses by status code | How many requests fail |
| p95 latency, Latency percentiles | How slow the slowest requests are |
| Requests in progress | Requests being handled right now |

Start the app with the monitoring stack:

```cmd
docker compose --profile monitoring up --build
```

- Grafana: `http://localhost:3000`. The dashboard opens as the home page; anonymous visitors can view it. Sign in as `admin` / `admin` to edit (Grafana asks you to change the password, or set `GRAFANA_ADMIN_PASSWORD` before starting).
- Prometheus: `http://localhost:9090`. Try the query `sum by (route) (rate(http_requests_total[1m]))`.

Both ports bind to `127.0.0.1` only. To see the panels react, open `http://localhost:8000/error` a few times and watch the error rate climb. Stop everything with `docker compose --profile monitoring down` (add `-v` to delete the stored metrics).

The Terraform configuration installs the same stack into the local cluster with Helm; see [terraform/local-kubernetes/README.md](terraform/local-kubernetes/README.md#monitoring-with-prometheus-and-grafana).

## Manage the Kubernetes deployment with Terraform

Build the local image from the repository root:

```cmd
docker build -t ops-observability-demo:local .
```

Then initialize and apply the Terraform configuration:

```cmd
cd terraform\local-kubernetes
terraform init
terraform validate
terraform plan
terraform apply
```

Type `yes` when Terraform asks to create the local namespace, Deployment, and Service. Check the deployment:

```cmd
kubectl -n ops-demo-terraform get pods,service
```

Access the service through a local port forward (keep this terminal open):

```cmd
kubectl port-forward -n ops-demo-terraform service/ops-demo 8001:80
```

Visit `http://localhost:8001/healthz`. If port 8001 is already in use, choose another local port such as `8002:80` and visit that port instead.

Change the replica count in `variables.tf`, then use `terraform plan` and `terraform apply` to observe the change. To remove the Terraform-managed local resources when finished:

```cmd
terraform destroy
```

Review the plan before applying or destroying resources. The steps above target the local Kubernetes context and do not provision AWS, EKS, or CloudWatch resources. The repository also retains a separate AWS EKS configuration under `terraform/`; applying it can create billable AWS resources.
