# PostgreSQL for records, Redis for the rate-limit counters the replicas share.

resource "azurerm_postgresql_flexible_server" "this" {
  #checkov:skip=CKV_AZURE_136:Geo-redundant backups follow var.geo_redundant_backup.
  #checkov:skip=CKV2_AZURE_57:The server is injected into the virtual network, so it has no public endpoint at all.
  name                              = "${var.name}-${random_string.suffix.result}"
  location                          = azurerm_resource_group.this.location
  resource_group_name               = azurerm_resource_group.this.name
  version                           = "17"
  sku_name                          = var.db_sku
  storage_mb                        = 32768
  auto_grow_enabled                 = true
  backup_retention_days             = 7
  geo_redundant_backup_enabled      = var.geo_redundant_backup
  administrator_login               = "foresight"
  administrator_password_wo         = ephemeral.azurerm_key_vault_secret.database_password.value
  administrator_password_wo_version = var.secrets_version
  delegated_subnet_id               = azurerm_subnet.database.id
  private_dns_zone_id               = azurerm_private_dns_zone.this["postgres"].id
  public_network_access_enabled     = false
  tags                              = local.tags

  dynamic "high_availability" {
    for_each = var.high_availability ? [1] : []
    content {
      mode = "ZoneRedundant"
    }
  }

  lifecycle { ignore_changes = [zone, high_availability[0].standby_availability_zone] }
  depends_on = [azurerm_private_dns_zone_virtual_network_link.this]
}

resource "azurerm_postgresql_flexible_server_configuration" "this" {
  for_each = {
    "require_secure_transport"   = "on"
    "ssl_min_protocol_version"   = "TLSv1.2"
    "log_checkpoints"            = "on"
    "log_connections"            = "on"
    "log_disconnections"         = "on"
    "connection_throttle.enable" = "on"
    "log_min_duration_statement" = "-1"  # off: it would log values, which can be personal data
    "pg_qs.query_capture_mode"   = "TOP" # Query Store shows slow queries without them
  }
  name      = each.key
  value     = each.value
  server_id = azurerm_postgresql_flexible_server.this.id
}

resource "azurerm_postgresql_flexible_server_database" "this" {
  name      = "foresight"
  server_id = azurerm_postgresql_flexible_server.this.id
}

resource "azurerm_management_lock" "database" {
  count      = var.deletion_protection ? 1 : 0
  name       = "${var.name}-database"
  scope      = azurerm_postgresql_flexible_server.this.id
  lock_level = "CanNotDelete"
  notes      = "Holds the records. Set deletion_protection = false to remove."
}

resource "azurerm_managed_redis" "this" {
  name                      = "${var.name}-${random_string.suffix.result}"
  location                  = azurerm_resource_group.this.location
  resource_group_name       = azurerm_resource_group.this.name
  sku_name                  = var.redis_sku
  high_availability_enabled = var.high_availability
  public_network_access     = "Disabled"
  tags                      = local.tags
  default_database {
    access_keys_authentication_enabled = true
    client_protocol                    = "Encrypted"
    clustering_policy                  = "NoCluster"
    eviction_policy                    = "VolatileTTL"
  }
}

resource "azurerm_private_endpoint" "this" {
  for_each = {
    redis = { id = azurerm_managed_redis.this.id, part = "redisEnterprise" }
    vault = { id = azurerm_key_vault.this.id, part = "vault" }
  }
  name                = "${var.name}-${each.key}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  subnet_id           = azurerm_subnet.endpoints.id
  tags                = local.tags
  private_service_connection {
    name                           = each.key
    private_connection_resource_id = each.value.id
    subresource_names              = [each.value.part]
    is_manual_connection           = false
  }
  private_dns_zone_group {
    name                 = each.key
    private_dns_zone_ids = [azurerm_private_dns_zone.this[each.key].id]
  }
}
