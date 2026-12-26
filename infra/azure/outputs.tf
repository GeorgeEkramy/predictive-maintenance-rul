output "url" {
  description = "Where the console answers."
  value       = var.enable_waf ? "https://${azurerm_cdn_frontdoor_endpoint.this[0].host_name}" : "https://${local.fqdn}"
}

output "key_vault" {
  description = "Read the first administrator's password here: secret admin-password."
  value       = azurerm_key_vault.this.name
}

output "container_app_environment_id" {
  description = "With the firewall on, approve the Front Door private link on this resource after the first apply."
  value       = azurerm_container_app_environment.this.id
}

output "log_analytics_workspace" {
  description = "Application, audit, database and firewall logs."
  value       = azurerm_log_analytics_workspace.this.name
}
