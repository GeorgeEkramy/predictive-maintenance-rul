# Each replica runs the console (nginx) and the API side by side; requests decide how many replicas run.

locals {
  app_name = var.name
  fqdn     = "${local.app_name}.${azurerm_container_app_environment.this.default_domain}"
  secret_env = {
    FORESIGHT_JWT_SECRET         = azurerm_key_vault_secret.jwt
    FORESIGHT_ADMIN_PASSWORD     = azurerm_key_vault_secret.admin
    FORESIGHT_DATABASE_URL       = azurerm_key_vault_secret.database_url
    FORESIGHT_RATE_LIMIT_STORAGE = azurerm_key_vault_secret.redis_url
  }
  api_env = {
    FORESIGHT_ENVIRONMENT   = "production"
    FORESIGHT_ALLOWED_HOSTS = jsonencode(compact([local.fqdn, var.domain, "localhost", "127.0.0.1"]))
    FORESIGHT_CORS_ORIGINS  = "[]"
    FORESIGHT_DEMO          = tostring(var.demo)
    FORESIGHT_SIGNUP        = tostring(var.signup)
    FORWARDED_ALLOW_IPS     = "127.0.0.1"
    SECRETS_VERSION         = tostring(var.secrets_version) # a new value restarts the replicas
  }
  # Only the platform's ingress can reach the console, so the address it reports is trusted. Behind Front Door the
  # visitor is in X-Azure-SocketIP, and only requests carrying our profile's ID are served.
  web_env = {
    API_UPSTREAM       = "127.0.0.1:8000"
    TRUSTED_PROXY_CIDR = "0.0.0.0/0"
    REAL_IP_HEADER     = var.enable_waf ? "X-Azure-SocketIP" : "X-Forwarded-For"
    FRONT_DOOR_ID      = var.enable_waf ? azurerm_cdn_frontdoor_profile.this[0].resource_guid : "any"
  }
}

resource "azurerm_log_analytics_workspace" "this" {
  name                = "${var.name}-logs"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  sku                 = "PerGB2018"
  retention_in_days   = var.log_retention_days
  tags                = local.tags
}

resource "azurerm_container_app_environment" "this" {
  name                       = "${var.name}-env"
  location                   = azurerm_resource_group.this.location
  resource_group_name        = azurerm_resource_group.this.name
  logs_destination           = "log-analytics"
  log_analytics_workspace_id = azurerm_log_analytics_workspace.this.id
  infrastructure_subnet_id   = azurerm_subnet.apps.id
  zone_redundancy_enabled    = var.high_availability
  public_network_access      = var.enable_waf ? "Disabled" : "Enabled" # behind the firewall only
  tags                       = local.tags
  workload_profile {
    name                  = "Consumption"
    workload_profile_type = "Consumption"
  }
}

resource "azurerm_container_app" "this" {
  name                         = local.app_name
  container_app_environment_id = azurerm_container_app_environment.this.id
  resource_group_name          = azurerm_resource_group.this.name
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"
  max_inactive_revisions       = 5
  tags                         = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.app.id]
  }

  dynamic "secret" {
    for_each = local.secret_env
    content {
      name                = secret.value.name
      key_vault_secret_id = secret.value.versionless_id
      identity            = azurerm_user_assigned_identity.app.id
    }
  }

  ingress {
    external_enabled           = true
    target_port                = 8080
    transport                  = "http"
    allow_insecure_connections = false
    traffic_weight {
      percentage      = 100
      latest_revision = true
    }
  }

  template {
    min_replicas = var.min_replicas
    max_replicas = var.max_replicas

    http_scale_rule {
      name                = "concurrency"
      concurrent_requests = "50"
    }

    container {
      name   = "web"
      image  = var.web_image
      cpu    = 0.25
      memory = "0.5Gi"

      dynamic "env" {
        for_each = local.web_env
        content {
          name  = env.key
          value = env.value
        }
      }
      liveness_probe {
        transport = "HTTP"
        port      = 8080
        path      = "/healthz"
      }
      readiness_probe {
        transport = "HTTP"
        port      = 8080
        path      = "/healthz"
      }
    }

    container {
      name   = "api"
      image  = var.api_image
      cpu    = 0.75
      memory = "1.5Gi"

      dynamic "env" {
        for_each = local.api_env
        content {
          name  = env.key
          value = env.value
        }
      }
      dynamic "env" {
        for_each = local.secret_env
        content {
          name        = env.key
          secret_name = env.value.name
        }
      }
      startup_probe {
        transport               = "HTTP"
        port                    = 8000
        path                    = "/healthz"
        interval_seconds        = 5
        failure_count_threshold = 30
        header {
          name  = "Host" # probes call by IP address, which the API's host allow-list would refuse
          value = "localhost"
        }
      }
      liveness_probe {
        transport = "HTTP"
        port      = 8000
        path      = "/healthz"
        header {
          name  = "Host" # probes call by IP address, which the API's host allow-list would refuse
          value = "localhost"
        }
      }
      readiness_probe {
        transport = "HTTP"
        port      = 8000
        path      = "/readyz" # includes the database
        header {
          name  = "Host" # probes call by IP address, which the API's host allow-list would refuse
          value = "localhost"
        }
      }
    }
  }

  depends_on = [azurerm_role_assignment.app, azurerm_private_endpoint.this, azurerm_postgresql_flexible_server_database.this]
}
