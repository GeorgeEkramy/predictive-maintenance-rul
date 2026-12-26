resource "azurerm_virtual_network" "this" {
  name                = "${var.name}-vnet"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  address_space       = ["10.30.0.0/16"]
  tags                = local.tags
}

resource "azurerm_subnet" "apps" {
  name                 = "apps"
  resource_group_name  = azurerm_resource_group.this.name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = ["10.30.0.0/23"]
  service_endpoint { service = "Microsoft.KeyVault" }
  delegation {
    name = "container-apps"
    service_delegation {
      name    = "Microsoft.App/environments"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

resource "azurerm_subnet" "database" {
  name                 = "database"
  resource_group_name  = azurerm_resource_group.this.name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = ["10.30.2.0/24"]
  delegation {
    name = "postgres"
    service_delegation {
      name    = "Microsoft.DBforPostgreSQL/flexibleServers"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

resource "azurerm_subnet" "endpoints" {
  name                              = "endpoints"
  resource_group_name               = azurerm_resource_group.this.name
  virtual_network_name              = azurerm_virtual_network.this.name
  address_prefixes                  = ["10.30.3.0/24"]
  private_endpoint_network_policies = "Enabled" # so that the rules below apply to the private endpoints
}

# Each data subnet accepts its own ports from the application and nothing else from the network. The application
# subnet keeps Azure's defaults: on this kind of environment its rules do not filter public traffic.
locals {
  subnets = {
    apps      = { id = azurerm_subnet.apps.id, ports = [] }
    database  = { id = azurerm_subnet.database.id, ports = ["5432", "6432"] }
    endpoints = { id = azurerm_subnet.endpoints.id, ports = ["443", "10000"] }
  }
}

resource "azurerm_network_security_group" "this" {
  for_each            = local.subnets
  name                = "${var.name}-${each.key}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  tags                = local.tags

  dynamic "security_rule" {
    for_each = length(each.value.ports) > 0 ? {
      AllowFromApps = { priority = 100, access = "Allow", source = "10.30.0.0/23", ports = each.value.ports }
      AllowOwnSubnet = {
        priority = 110, access = "Allow", source = each.key == "database" ? "10.30.2.0/24" : "10.30.3.0/24",
        ports    = each.value.ports
      }
      DenyOtherNetwork = { priority = 4000, access = "Deny", source = "VirtualNetwork", ports = ["0-65535"] }
    } : {}
    content {
      name                       = security_rule.key
      priority                   = security_rule.value.priority
      direction                  = "Inbound"
      access                     = security_rule.value.access
      protocol                   = "*"
      source_address_prefix      = security_rule.value.source
      source_port_range          = "*"
      destination_address_prefix = "*"
      destination_port_ranges    = security_rule.value.ports
    }
  }
}

resource "azurerm_subnet_network_security_group_association" "this" {
  for_each                  = local.subnets
  subnet_id                 = each.value.id
  network_security_group_id = azurerm_network_security_group.this[each.key].id
}

resource "azurerm_private_dns_zone" "this" {
  for_each = {
    postgres = "${var.name}.postgres.database.azure.com"
    redis    = "privatelink.redis.azure.net"
    vault    = "privatelink.vaultcore.azure.net"
  }
  name                = each.value
  resource_group_name = azurerm_resource_group.this.name
  tags                = local.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "this" {
  for_each            = azurerm_private_dns_zone.this
  name                = each.key
  private_dns_zone_id = each.value.id
  virtual_network_id  = azurerm_virtual_network.this.id
}
