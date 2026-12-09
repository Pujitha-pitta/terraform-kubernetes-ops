# Terraform Local Kubernetes Lab

This configuration uses Terraform to create a namespace, a three-replica app Deployment (with Prometheus scrape annotations), a PodDisruptionBudget, and a ClusterIP Service in your local Docker Desktop Kubernetes cluster. It does not call AWS or create billable cloud resources.

## Before you begin

- Docker Desktop is running.
- Docker Desktop Kubernetes is active and kubectl get nodes shows docker-desktop as Ready.
- The image ops-observability-demo:local exists locally. Build it from the project root with docker compose build if needed.

## Learn the Terraform workflow

Open Command Prompt in the repository root and enter this directory:

    cd terraform\local-kubernetes

Initialize the directory. This downloads the Kubernetes provider; it does not create cluster resources:

    terraform init

Format and inspect the configuration:

    terraform fmt
    terraform validate

Create a proposed change plan:

    terraform plan

Read the plan. For the app it should show one namespace, one Deployment, one PodDisruptionBudget, and one Service to be added, in the local docker-desktop cluster. With monitoring enabled (the default) it also adds a monitoring namespace, Prometheus and Grafana Helm releases, a dashboard ConfigMap, and a generated Grafana password. To create them locally, run:

    terraform apply

Type yes when Terraform asks to confirm. This only updates your local Kubernetes cluster; it does not create AWS resources.

Check the result:

    kubectl get pods,service -n ops-demo-terraform

Access the app from another Command Prompt:

    kubectl port-forward service/ops-demo 8000:80 -n ops-demo-terraform

Open http://localhost:8000/healthz. Keep the port-forward window open while using the local app.

## Monitoring with Prometheus and Grafana

monitoring.tf installs the Prometheus and Grafana Helm charts into the monitoring namespace. Prometheus finds the app pods through the prometheus.io/scrape annotations on the Deployment, and Grafana loads the same Ops Demo Service dashboard as the Docker Compose stack (monitoring/grafana/dashboards/ops-demo.json). Set enable_monitoring = false to skip it.

Check the pods:

    kubectl get pods -n monitoring

Open Grafana from another Command Prompt:

    kubectl port-forward service/grafana 3000:80 -n monitoring

Visit http://localhost:3000 and sign in as admin. Show the generated password with:

    terraform output -raw grafana_admin_password

Open Prometheus the same way with kubectl port-forward service/prometheus-server 9090:80 -n monitoring, then check Status > Targets: the three ops-demo pods should be listed as up. Generate traffic through the app port-forward (including a few requests to /error) and watch the dashboard update.

## Experiment with desired state

Change the replica count in variables.tf from 3 to 2, then run terraform plan and terraform apply again. Terraform updates the deployment; Kubernetes removes one pod. Return the value to 3 and apply again.

## Clean up

After the lesson, stop the port-forward with Ctrl+C and remove the Terraform-managed local resources:

    terraform destroy

Confirm with yes. Terraform removes only the resources tracked in this local configuration. The earlier ops-demo deployment in the separate ops-demo namespace remains untouched.

## What this demonstrates

- Terraform providers, variables, resources, state, plan, apply, and destroy.
- Kubernetes namespaces, Deployments, Services, PodDisruptionBudgets, probes, resource limits, and desired replica counts.
- Helm releases managed by Terraform, and Prometheus pod discovery through annotations.
- Local IaC workflow without AWS usage or cloud charges.

The AWS EKS configuration in the parent terraform directory is a separate optional track. Applying it creates paid AWS resources; use it only after reviewing the current cost estimate.
