# Optional (var.enable_waf): Front Door Premium with Microsoft's managed OWASP and bot rules and a rate limit,
# reaching the application over a private link. The application then has no public address.
#
# The private link needs one approval after the first apply:
#   az network private-endpoint-connection list --id <environment id>   then ... approve --id <connection id>

resource "azurerm_cdn_frontdoor_profile" "this" {
  count               = var.enable_waf ? 1 : 0
  name                = "${var.name}-fd"
  resource_group_name = azurerm_resource_group.this.name
  sku_name            = "Premium_AzureFrontDoor"
  tags                = local.tags
}

resource "azurerm_cdn_frontdoor_endpoint" "this" {
  count                    = var.enable_waf ? 1 : 0
  name                     = "${var.name}-${random_string.suffix.result}"
  cdn_frontdoor_profile_id = azurerm_cdn_frontdoor_profile.this[0].id
  tags                     = local.tags
}

resource "azurerm_cdn_frontdoor_origin_group" "this" {
  count                    = var.enable_waf ? 1 : 0
  name                     = "app"
  cdn_frontdoor_profile_id = azurerm_cdn_frontdoor_profile.this[0].id

  load_balancing {
    sample_size                 = 4
    successful_samples_required = 3
  }
  health_probe {
    protocol            = "Https"
    request_type        = "GET"
    path                = "/healthz"
    interval_in_seconds = 100
  }
}

resource "azurerm_cdn_frontdoor_origin" "this" {
  count                          = var.enable_waf ? 1 : 0
  name                           = "app"
  cdn_frontdoor_origin_group_id  = azurerm_cdn_frontdoor_origin_group.this[0].id
  enabled                        = true
  host_name                      = local.fqdn
  origin_host_header             = local.fqdn
  certificate_name_check_enabled = true

  private_link {
    request_message        = "${var.name} Front Door"
    target_type            = "managedEnvironments"
    location               = azurerm_resource_group.this.location
    private_link_target_id = azurerm_container_app_environment.this.id
  }

  depends_on = [azurerm_container_app.this]
}

resource "azurerm_cdn_frontdoor_route" "this" {
  count                         = var.enable_waf ? 1 : 0
  name                          = "everything"
  cdn_frontdoor_endpoint_id     = azurerm_cdn_frontdoor_endpoint.this[0].id
  cdn_frontdoor_origin_group_id = azurerm_cdn_frontdoor_origin_group.this[0].id
  cdn_frontdoor_origin_ids      = [azurerm_cdn_frontdoor_origin.this[0].id]
  patterns_to_match             = ["/*"]
  supported_protocols           = ["Http", "Https"]
  https_redirect_enabled        = true
  forwarding_protocol           = "HttpsOnly"
}

resource "azurerm_cdn_frontdoor_firewall_policy" "this" {
  count               = var.enable_waf ? 1 : 0
  name                = "${replace(var.name, "-", "")}waf"
  resource_group_name = azurerm_resource_group.this.name
  sku_name            = azurerm_cdn_frontdoor_profile.this[0].sku_name
  mode                = "Prevention"
  tags                = local.tags

  custom_rule {
    name                           = "RateLimitPerAddress"
    priority                       = 100
    type                           = "RateLimitRule"
    action                         = "Block"
    rate_limit_duration_in_minutes = 1
    rate_limit_threshold           = var.waf_requests_per_minute
    match_condition {
      match_variable = "SocketAddr"
      operator       = "IPMatch"
      match_values   = ["0.0.0.0/0", "::/0"]
    }
  }

  managed_rule {
    type    = "Microsoft_DefaultRuleSet" # OWASP Top 10
    version = "2.1"
    action  = "Block"
  }

  managed_rule {
    type    = "Microsoft_BotManagerRuleSet"
    version = "1.1"
    action  = "Block"
  }
}

resource "azurerm_cdn_frontdoor_security_policy" "this" {
  count                    = var.enable_waf ? 1 : 0
  name                     = "waf"
  cdn_frontdoor_profile_id = azurerm_cdn_frontdoor_profile.this[0].id

  security_policies {
    firewall {
      cdn_frontdoor_firewall_policy_id = azurerm_cdn_frontdoor_firewall_policy.this[0].id
      association {
        patterns_to_match = ["/*"]
        domain {
          cdn_frontdoor_domain_id = azurerm_cdn_frontdoor_endpoint.this[0].id
        }
      }
    }
  }
}
