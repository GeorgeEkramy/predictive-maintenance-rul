# Each instance runs the console (nginx) and the API side by side; concurrency decides how many run.

locals {
  run_host = "${var.name}-${data.google_project.this.number}.${var.region}.run.app" # Cloud Run's deterministic URL
  # Cloud Run pulls from Artifact Registry, which mirrors the public images on ghcr.io.
  mirror = "${var.region}-docker.pkg.dev/${var.project}/${google_artifact_registry_repository.ghcr.repository_id}"
  api_env = {
    FORESIGHT_ENVIRONMENT   = "production"
    FORESIGHT_ALLOWED_HOSTS = jsonencode(compact([local.run_host, var.domain, "localhost", "127.0.0.1"]))
    FORESIGHT_CORS_ORIGINS  = "[]"
    FORESIGHT_DEMO          = tostring(var.demo)
    FORESIGHT_SIGNUP        = tostring(var.signup)
    FORWARDED_ALLOW_IPS     = "127.0.0.1"
    SECRETS_VERSION         = tostring(var.secrets_version) # a new value rolls a new revision
  }
  # Only Google's front end can reach the console. Behind the load balancer the visitor's address is in X-Client-IP,
  # which the balancer sets, replacing anything the visitor sent.
  web_env = {
    API_UPSTREAM       = "127.0.0.1:8000"
    TRUSTED_PROXY_CIDR = "0.0.0.0/0"
    REAL_IP_HEADER     = var.enable_waf ? "X-Client-IP" : "X-Forwarded-For"
  }
}

resource "google_artifact_registry_repository" "ghcr" {
  #checkov:skip=CKV_GCP_84:A mirror of public images: nothing confidential to encrypt with our own key.
  repository_id = "${var.name}-ghcr"
  location      = var.region
  format        = "DOCKER"
  mode          = "REMOTE_REPOSITORY"
  remote_repository_config {
    docker_repository {
      custom_repository { uri = "https://ghcr.io" }
    }
  }
  depends_on = [google_project_service.this]
}

resource "google_cloud_run_v2_service" "this" {
  name                = var.name
  location            = var.region
  ingress             = var.enable_waf ? "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER" : "INGRESS_TRAFFIC_ALL"
  deletion_protection = var.deletion_protection

  template {
    service_account                  = google_service_account.app.email
    execution_environment            = "EXECUTION_ENVIRONMENT_GEN2"
    max_instance_request_concurrency = 80
    timeout                          = "120s" # a large upload on a slow line; the proxy waits as long

    scaling {
      min_instance_count = var.min_instances
      max_instance_count = var.max_instances
    }

    vpc_access {
      egress = "PRIVATE_RANGES_ONLY"
      network_interfaces {
        network    = google_compute_network.this.id
        subnetwork = google_compute_subnetwork.this.id
      }
    }

    volumes {
      name = "redis-ca"
      secret {
        secret = google_secret_manager_secret.this["redis-ca"].secret_id
        items {
          version = "latest"
          path    = "ca.pem"
        }
      }
    }

    containers {
      name       = "web"
      image      = "${local.mirror}/${var.web_image}"
      depends_on = ["api"]
      ports { container_port = 8080 }
      resources {
        limits = { cpu = "1", memory = "256Mi" }
      }
      dynamic "env" {
        for_each = local.web_env
        content {
          name  = env.key
          value = env.value
        }
      }
      liveness_probe {
        http_get {
          path = "/healthz"
          port = 8080
        }
      }
    }

    containers {
      name  = "api"
      image = "${local.mirror}/${var.api_image}"
      resources {
        limits = { cpu = "1", memory = "1Gi" }
      }
      volume_mounts {
        name       = "redis-ca"
        mount_path = dirname(local.redis_ca_path)
      }
      dynamic "env" {
        for_each = local.api_env
        content {
          name  = env.key
          value = env.value
        }
      }
      dynamic "env" {
        for_each = local.secret_names
        content {
          name = env.key
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.this[env.value].secret_id
              version = "latest"
            }
          }
        }
      }
      # The API refuses unknown Host headers, so the probes say they are localhost.
      startup_probe {
        initial_delay_seconds = 5
        period_seconds        = 5
        failure_threshold     = 24
        http_get {
          path = "/readyz"
          port = 8000
          http_headers {
            name  = "Host"
            value = "localhost"
          }
        }
      }
      liveness_probe {
        http_get {
          path = "/healthz"
          port = 8000
          http_headers {
            name  = "Host"
            value = "localhost"
          }
        }
      }
    }
  }

  depends_on = [
    google_secret_manager_secret_version.jwt,
    google_secret_manager_secret_version.admin,
    google_secret_manager_secret_version.database_url,
    google_secret_manager_secret_version.redis_url,
    google_secret_manager_secret_version.redis_ca,
    google_secret_manager_secret_iam_member.app,
    google_sql_database.this,
    google_sql_user.this,
  ]
}

# The console has its own sign-in; public = false requires Google IAM in front of it as well.
resource "google_cloud_run_v2_service_iam_member" "public" {
  count    = var.public ? 1 : 0
  name     = google_cloud_run_v2_service.this.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}
