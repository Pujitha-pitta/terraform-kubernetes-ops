# Prometheus + Grafana for the local cluster, installed with Helm.
#
# Prometheus discovers the app pods through the prometheus.io/* annotations on
# the Deployment (the chart's default "kubernetes-pods" scrape job). Grafana gets
# a provisioned Prometheus data source and the dashboard from
# monitoring/grafana/dashboards, the same file the Docker Compose stack uses.

locals {
  monitoring_count = var.enable_monitoring ? 1 : 0
  dashboard_file   = "${path.module}/../../monitoring/grafana/dashboards/ops-demo.json"
}

resource "kubernetes_namespace_v1" "monitoring" {
  count = local.monitoring_count

  metadata {
    name = var.monitoring_namespace
    labels = {
      "app.kubernetes.io/managed-by" = "terraform"
    }
  }
}

resource "helm_release" "prometheus" {
  count = local.monitoring_count

  name       = "prometheus"
  repository = "https://prometheus-community.github.io/helm-charts"
  chart      = "prometheus"
  version    = "31.0.2"
  namespace  = kubernetes_namespace_v1.monitoring[0].metadata[0].name
  timeout    = 600

  # Keep the lab light: only the Prometheus server, no extra exporters.
  values = [yamlencode({
    alertmanager               = { enabled = false }
    "kube-state-metrics"       = { enabled = false }
    "prometheus-node-exporter" = { enabled = false }
    "prometheus-pushgateway"   = { enabled = false }
    server = {
      retention        = "2d"
      persistentVolume = { enabled = false }
      resources = {
        requests = { cpu = "100m", memory = "256Mi" }
        limits   = { memory = "512Mi" }
      }
    }
  })]
}

resource "random_password" "grafana_admin" {
  count = local.monitoring_count

  length  = 24
  special = false
}

resource "kubernetes_config_map_v1" "ops_demo_dashboard" {
  count = local.monitoring_count

  metadata {
    name      = "ops-demo-dashboard"
    namespace = kubernetes_namespace_v1.monitoring[0].metadata[0].name
  }

  data = {
    "ops-demo.json" = file(local.dashboard_file)
  }
}

resource "helm_release" "grafana" {
  count = local.monitoring_count

  name       = "grafana"
  repository = "https://grafana-community.github.io/helm-charts"
  chart      = "grafana"
  version    = "14.8.0"
  namespace  = kubernetes_namespace_v1.monitoring[0].metadata[0].name
  timeout    = 600

  values = [yamlencode({
    adminUser     = "admin"
    persistence   = { enabled = false }
    testFramework = { enabled = false }
    resources = {
      requests = { cpu = "50m", memory = "128Mi" }
      limits   = { memory = "256Mi" }
    }
    "grafana.ini" = {
      analytics = { reporting_enabled = false, check_for_updates = false }
      dashboards = {
        default_home_dashboard_path = "/var/lib/grafana/dashboards/ops-lab/ops-demo.json"
      }
    }
    datasources = {
      "datasources.yaml" = {
        apiVersion = 1
        datasources = [{
          name      = "Prometheus"
          uid       = "prometheus"
          type      = "prometheus"
          access    = "proxy"
          isDefault = true
          url       = "http://prometheus-server.${var.monitoring_namespace}.svc.cluster.local"
        }]
      }
    }
    dashboardProviders = {
      "dashboardproviders.yaml" = {
        apiVersion = 1
        providers = [{
          name            = "ops-lab"
          orgId           = 1
          folder          = ""
          type            = "file"
          disableDeletion = true
          options         = { path = "/var/lib/grafana/dashboards/ops-lab" }
        }]
      }
    }
    dashboardsConfigMaps = {
      "ops-lab" = kubernetes_config_map_v1.ops_demo_dashboard[0].metadata[0].name
    }
  })]

  set_sensitive = [{
    name  = "adminPassword"
    value = random_password.grafana_admin[0].result
  }]

  depends_on = [helm_release.prometheus]
}
