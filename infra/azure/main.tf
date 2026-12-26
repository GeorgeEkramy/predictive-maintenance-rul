# Azure: Container Apps (console + API) -> PostgreSQL Flexible Server and Managed Redis, both reachable only from
# the virtual network. Secrets live in Key Vault. Optionally Front Door with a firewall in front (edge.tf).

data "azurerm_client_config" "current" {}

locals {
  tags = { project = var.name, environment = var.environment, managed_by = "terraform" }
}

resource "random_string" "suffix" {
  length  = 6
  special = false
  upper   = false
}

resource "azurerm_resource_group" "this" {
  name     = "${var.name}-rg"
  location = var.location
  tags     = local.tags
}
