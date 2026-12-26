# Passwords are generated as ephemeral values and written with write-only arguments, so they never enter the
# Terraform state or plan; Key Vault is the only place that holds them. The one exception is the cache key, which
# Azure issues itself and reports back into the state.

ephemeral "random_password" "jwt" {
  length  = 64
  special = false
}

ephemeral "random_password" "admin" {
  length  = 24
  special = false
}

ephemeral "random_password" "database" {
  length  = 32
  special = false
}

resource "azurerm_key_vault" "this" {
  name                       = "${var.name}-${random_string.suffix.result}-kv"
  location                   = azurerm_resource_group.this.location
  resource_group_name        = azurerm_resource_group.this.name
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku_name                   = "standard"
  rbac_authorization_enabled = true
  purge_protection_enabled   = true
  soft_delete_retention_days = 7
  tags                       = local.tags

  # Deny by default: only the application subnet and the machines running Terraform get in.
  network_acls {
    default_action             = "Deny"
    bypass                     = "AzureServices"
    virtual_network_subnet_ids = [azurerm_subnet.apps.id]
    ip_rules                   = var.deployer_ip_ranges
  }
}

resource "azurerm_user_assigned_identity" "app" {
  name                = "${var.name}-app"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
}

resource "azurerm_role_assignment" "deployer" {
  scope                = azurerm_key_vault.this.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = data.azurerm_client_config.current.object_id
}

resource "azurerm_role_assignment" "app" {
  scope                = azurerm_key_vault.this.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.app.principal_id
}

#trivy:ignore:AVD-AZU-0017
resource "azurerm_key_vault_secret" "jwt" {
  #checkov:skip=CKV_AZURE_41:An expiry date would stop the application; rotate with secrets_version.
  name             = "jwt-secret"
  value_wo         = ephemeral.random_password.jwt.result
  value_wo_version = var.secrets_version
  key_vault_id     = azurerm_key_vault.this.id
  content_type     = "text/plain"
  depends_on       = [azurerm_role_assignment.deployer]
}

#trivy:ignore:AVD-AZU-0017
resource "azurerm_key_vault_secret" "admin" {
  #checkov:skip=CKV_AZURE_41:An expiry date would stop the application; rotate with secrets_version.
  name             = "admin-password"
  value_wo         = ephemeral.random_password.admin.result
  value_wo_version = var.secrets_version
  key_vault_id     = azurerm_key_vault.this.id
  content_type     = "text/plain"
  depends_on       = [azurerm_role_assignment.deployer]
}

#trivy:ignore:AVD-AZU-0017
resource "azurerm_key_vault_secret" "database_password" {
  #checkov:skip=CKV_AZURE_41:An expiry date would stop the application; rotate with secrets_version.
  name             = "database-password"
  value_wo         = ephemeral.random_password.database.result
  value_wo_version = var.secrets_version
  key_vault_id     = azurerm_key_vault.this.id
  content_type     = "text/plain"
  depends_on       = [azurerm_role_assignment.deployer]
}

ephemeral "azurerm_key_vault_secret" "database_password" {
  name         = azurerm_key_vault_secret.database_password.name
  version      = azurerm_key_vault_secret.database_password.version # unknown until written, so read after writing
  key_vault_id = azurerm_key_vault.this.id
}

#trivy:ignore:AVD-AZU-0017
resource "azurerm_key_vault_secret" "database_url" {
  #checkov:skip=CKV_AZURE_41:An expiry date would stop the application; rotate with secrets_version.
  name             = "database-url"
  value_wo         = "postgresql+psycopg://foresight:${ephemeral.azurerm_key_vault_secret.database_password.value}@${azurerm_postgresql_flexible_server.this.fqdn}:5432/foresight?sslmode=require"
  value_wo_version = var.secrets_version
  key_vault_id     = azurerm_key_vault.this.id
  content_type     = "text/plain"
  lifecycle {
    replace_triggered_by = [azurerm_postgresql_flexible_server.this.fqdn] # a new database has a new address
  }
}

#trivy:ignore:AVD-AZU-0017
resource "azurerm_key_vault_secret" "redis_url" {
  #checkov:skip=CKV_AZURE_41:An expiry date would stop the application; rotate with secrets_version.
  name         = "redis-url"
  value        = "rediss://:${azurerm_managed_redis.this.default_database[0].primary_access_key}@${azurerm_managed_redis.this.hostname}:${azurerm_managed_redis.this.default_database[0].port}"
  key_vault_id = azurerm_key_vault.this.id
  content_type = "text/plain"
  depends_on   = [azurerm_role_assignment.deployer]
}
