# Audit and access logs go to the same workspace as the application's; alerts cover errors, restarts and a full
# or busy database.

locals {
  diagnosed = merge(
    { vault = { id = azurerm_key_vault.this.id, logs = ["AuditEvent"] } },
    { database = { id = azurerm_postgresql_flexible_server.this.id, logs = ["PostgreSQLLogs"] } },
    var.enable_waf ? {
      frontdoor = {
        id   = azurerm_cdn_frontdoor_profile.this[0].id
        logs = ["FrontDoorAccessLog", "FrontDoorWebApplicationFirewallLog"]
      }
    } : {},
  )
  alerts = {
    server-errors  = { scope = azurerm_container_app.this.id, namespace = "Microsoft.App/containerApps", metric = "Requests", aggregation = "Total", threshold = 10, errors_only = true }
    restarts       = { scope = azurerm_container_app.this.id, namespace = "Microsoft.App/containerApps", metric = "RestartCount", aggregation = "Maximum", threshold = 3, errors_only = false }
    database-cpu   = { scope = azurerm_postgresql_flexible_server.this.id, namespace = "Microsoft.DBforPostgreSQL/flexibleServers", metric = "cpu_percent", aggregation = "Average", threshold = 80, errors_only = false }
    database-space = { scope = azurerm_postgresql_flexible_server.this.id, namespace = "Microsoft.DBforPostgreSQL/flexibleServers", metric = "storage_percent", aggregation = "Average", threshold = 80, errors_only = false }
  }
}

resource "azurerm_monitor_diagnostic_setting" "this" {
  for_each                   = local.diagnosed
  name                       = "to-log-analytics"
  target_resource_id         = each.value.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.this.id

  dynamic "enabled_log" {
    for_each = each.value.logs
    content {
      category = enabled_log.value
    }
  }
}

resource "azurerm_monitor_action_group" "this" {
  name                = "${var.name}-alerts"
  resource_group_name = azurerm_resource_group.this.name
  short_name          = substr(var.name, 0, 12)
  tags                = local.tags

  dynamic "email_receiver" {
    for_each = var.alert_email != "" ? [var.alert_email] : []
    content {
      name          = "owner"
      email_address = email_receiver.value
    }
  }
}

resource "azurerm_monitor_metric_alert" "this" {
  for_each            = local.alerts
  name                = "${var.name}-${each.key}"
  resource_group_name = azurerm_resource_group.this.name
  scopes              = [each.value.scope]
  severity            = 2
  frequency           = "PT5M"
  window_size         = "PT15M"
  tags                = local.tags

  criteria {
    metric_namespace = each.value.namespace
    metric_name      = each.value.metric
    aggregation      = each.value.aggregation
    operator         = "GreaterThan"
    threshold        = each.value.threshold

    dynamic "dimension" {
      for_each = each.value.errors_only ? [1] : []
      content {
        name     = "statusCodeCategory"
        operator = "Include"
        values   = ["5xx"]
      }
    }
  }

  action {
    action_group_id = azurerm_monitor_action_group.this.id
  }
}
