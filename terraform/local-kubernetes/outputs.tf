output "namespace" {
  description = "Dedicated Kubernetes namespace managed by Terraform."
  value       = kubernetes_namespace_v1.app.metadata[0].name
}

output "deployment" {
  description = "Deployment name managed by Terraform."
  value       = kubernetes_deployment_v1.app.metadata[0].name
}

output "service" {
  description = "Internal Kubernetes service name and type."
  value = {
    name = kubernetes_service_v1.app.metadata[0].name
    type = kubernetes_service_v1.app.spec[0].type
  }
}

output "replicas" {
  description = "Desired pod count."
  value       = var.replicas
}

output "grafana_admin_password" {
  description = "Grafana admin password. Show it with: terraform output -raw grafana_admin_password"
  value       = var.enable_monitoring ? random_password.grafana_admin[0].result : null
  sensitive   = true
}

output "monitoring_access" {
  description = "Port-forward commands for Prometheus and Grafana."
  value = var.enable_monitoring ? {
    prometheus = "kubectl -n ${var.monitoring_namespace} port-forward service/prometheus-server 9090:80"
    grafana    = "kubectl -n ${var.monitoring_namespace} port-forward service/grafana 3000:80"
  } : null
}
