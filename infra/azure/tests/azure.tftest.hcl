# `terraform test`: plans the whole stack against a mocked Azure, so no account or credentials are needed.

mock_provider "azurerm" {
  mock_data "azurerm_client_config" {
    defaults = { tenant_id = "00000000-0000-0000-0000-000000000001", object_id = "00000000-0000-0000-0000-000000000002" }
  }
  mock_resource "azurerm_resource_group" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test" }
  }
  mock_resource "azurerm_virtual_network" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.Network/virtualNetworks/test" }
  }
  mock_resource "azurerm_subnet" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.Network/virtualNetworks/test/subnets/test" }
  }
  mock_resource "azurerm_network_security_group" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.Network/networkSecurityGroups/test" }
  }
  mock_resource "azurerm_private_dns_zone" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.Network/privateDnsZones/test.example.com" }
  }
  mock_resource "azurerm_postgresql_flexible_server" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.DBforPostgreSQL/flexibleServers/test" }
  }
  mock_resource "azurerm_managed_redis" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.Cache/redisEnterprise/test" }
  }
  mock_resource "azurerm_key_vault" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.KeyVault/vaults/test" }
  }
  mock_resource "azurerm_user_assigned_identity" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.ManagedIdentity/userAssignedIdentities/test", principal_id = "00000000-0000-0000-0000-000000000003", client_id = "00000000-0000-0000-0000-000000000004" }
  }
  mock_resource "azurerm_log_analytics_workspace" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.OperationalInsights/workspaces/test" }
  }
  mock_resource "azurerm_container_app_environment" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.App/managedEnvironments/test" }
  }
  mock_resource "azurerm_container_app" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.App/containerApps/test" }
  }
  mock_resource "azurerm_cdn_frontdoor_profile" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.Cdn/profiles/test" }
  }
  mock_resource "azurerm_cdn_frontdoor_endpoint" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.Cdn/profiles/test/afdEndpoints/test" }
  }
  mock_resource "azurerm_cdn_frontdoor_origin_group" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.Cdn/profiles/test/originGroups/test" }
  }
  mock_resource "azurerm_cdn_frontdoor_origin" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.Cdn/profiles/test/originGroups/test/origins/test" }
  }
  mock_resource "azurerm_cdn_frontdoor_firewall_policy" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.Network/frontDoorWebApplicationFirewallPolicies/test" }
  }
  mock_resource "azurerm_monitor_action_group" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/test/providers/Microsoft.Insights/actionGroups/test" }
  }
  mock_resource "azurerm_key_vault_secret" {
    defaults = { versionless_id = "https://test.vault.azure.net/secrets/test", version = "1" }
  }
  mock_ephemeral "azurerm_key_vault_secret" {
    defaults = { value = "aaaaaaaaaaaaaaaaaaaaaaaa" }
  }
}

variables {
  subscription_id    = "00000000-0000-0000-0000-000000000000"
  deployer_ip_ranges = ["203.0.113.10"]
}

run "data_has_no_public_address_and_no_password_is_in_the_state" {
  command = plan

  assert {
    condition     = azurerm_postgresql_flexible_server.this.public_network_access_enabled == false
    error_message = "The database must have no public address."
  }
  assert {
    condition     = azurerm_managed_redis.this.public_network_access == "Disabled"
    error_message = "The cache must have no public address."
  }
  assert {
    condition     = azurerm_postgresql_flexible_server.this.administrator_password == null && azurerm_key_vault_secret.database_url.value == null
    error_message = "Passwords must be written with write-only arguments only."
  }
  assert {
    condition     = azurerm_key_vault.this.network_acls[0].default_action == "Deny" && azurerm_key_vault.this.purge_protection_enabled
    error_message = "The vault must deny by default and resist purging."
  }
  assert {
    condition     = length(azurerm_cdn_frontdoor_profile.this) == 0 && azurerm_container_app_environment.this.public_network_access == "Enabled"
    error_message = "Without the firewall the app is served directly."
  }
}

run "behind_the_firewall_the_app_has_no_public_address" {
  command = plan

  variables {
    enable_waf = true
  }

  assert {
    condition     = azurerm_container_app_environment.this.public_network_access == "Disabled"
    error_message = "Nothing may reach the app around the firewall."
  }
  assert {
    condition     = azurerm_cdn_frontdoor_firewall_policy.this[0].mode == "Prevention"
    error_message = "The firewall must block, not only watch."
  }
}

run "high_availability_needs_a_size_that_supports_it" {
  command = plan

  variables {
    high_availability = true
  }

  expect_failures = [var.high_availability]
}

run "high_availability_adds_standbys" {
  command = plan

  variables {
    high_availability = true
    db_sku            = "GP_Standard_D2ds_v5"
  }

  assert {
    condition     = length(azurerm_postgresql_flexible_server.this.high_availability) == 1 && azurerm_managed_redis.this.high_availability_enabled
    error_message = "Database and cache must each have a standby."
  }
}

# Applying against the mock walks the whole dependency graph, including writing and reading back the secrets.
run "the_whole_stack_applies" {
  command = apply

  variables {
    enable_waf = true
  }

  assert {
    condition     = output.url != ""
    error_message = "The stack must report where it answers."
  }
}
