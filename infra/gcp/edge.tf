# Optional (var.enable_waf): a global HTTPS load balancer with Cloud Armor's OWASP rules and a rate limit. The
# service then accepts traffic from the load balancer only.

locals {
  waf = var.enable_waf ? 1 : 0
  # Cloud Armor's preconfigured rule sets (OWASP Core Rule Set 4.22)
  owasp = ["sqli", "xss", "lfi", "rfi", "rce", "scannerdetection", "protocolattack", "sessionfixation"]
}

resource "google_compute_security_policy" "this" {
  count = local.waf
  name  = "${var.name}-armor"

  adaptive_protection_config {
    layer_7_ddos_defense_config { enable = true }
  }
  advanced_options_config {
    json_parsing = "STANDARD"
    log_level    = "NORMAL"
  }

  rule {
    action      = "deny(403)"
    priority    = 100
    description = "Log4j remote code execution"
    match {
      expr { expression = "evaluatePreconfiguredExpr('cve-canary')" }
    }
  }

  dynamic "rule" {
    for_each = local.owasp
    content {
      action      = "deny(403)"
      priority    = 1000 + rule.key
      description = "OWASP: ${rule.value}"
      match {
        expr { expression = "evaluatePreconfiguredWaf('${rule.value}-v422-stable', {'sensitivity': 1})" }
      }
    }
  }

  rule {
    action      = "throttle"
    priority    = 2000
    description = "Rate limit per address"
    match {
      versioned_expr = "SRC_IPS_V1"
      config { src_ip_ranges = ["*"] }
    }
    rate_limit_options {
      conform_action = "allow"
      exceed_action  = "deny(429)"
      enforce_on_key = "IP"
      rate_limit_threshold {
        count        = var.waf_requests_per_minute
        interval_sec = 60
      }
    }
  }

  rule {
    action      = "allow"
    priority    = 2147483647
    description = "Everything else"
    match {
      versioned_expr = "SRC_IPS_V1"
      config { src_ip_ranges = ["*"] }
    }
  }
}

resource "google_compute_region_network_endpoint_group" "this" {
  count                 = local.waf
  name                  = var.name
  region                = var.region
  network_endpoint_type = "SERVERLESS"
  cloud_run { service = google_cloud_run_v2_service.this.name }
}

resource "google_compute_backend_service" "this" {
  count                  = local.waf
  name                   = var.name
  load_balancing_scheme  = "EXTERNAL_MANAGED"
  protocol               = "HTTPS"
  security_policy        = google_compute_security_policy.this[0].id
  custom_request_headers = ["X-Client-IP:{client_ip_address}"]
  backend { group = google_compute_region_network_endpoint_group.this[0].id }
  log_config {
    enable      = true
    sample_rate = 1
  }
}

resource "google_compute_global_address" "edge" {
  count = local.waf
  name  = "${var.name}-edge"
}

resource "google_compute_managed_ssl_certificate" "this" {
  count = local.waf
  name  = var.name
  managed { domains = [var.domain] }
}

resource "google_compute_ssl_policy" "this" {
  count           = local.waf
  name            = var.name
  profile         = "MODERN"
  min_tls_version = "TLS_1_2"
}

resource "google_compute_url_map" "https" {
  count           = local.waf
  name            = var.name
  default_service = google_compute_backend_service.this[0].id
}

resource "google_compute_target_https_proxy" "this" {
  count            = local.waf
  name             = var.name
  url_map          = google_compute_url_map.https[0].id
  ssl_certificates = [google_compute_managed_ssl_certificate.this[0].id]
  ssl_policy       = google_compute_ssl_policy.this[0].id
}

resource "google_compute_global_forwarding_rule" "https" {
  count                 = local.waf
  name                  = "${var.name}-https"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  ip_address            = google_compute_global_address.edge[0].id
  port_range            = "443"
  target                = google_compute_target_https_proxy.this[0].id
}

# Port 80 only redirects to HTTPS.
resource "google_compute_url_map" "redirect" {
  count = local.waf
  name  = "${var.name}-redirect"
  default_url_redirect {
    https_redirect = true
    strip_query    = false
  }
}

resource "google_compute_target_http_proxy" "redirect" {
  count   = local.waf
  name    = "${var.name}-redirect"
  url_map = google_compute_url_map.redirect[0].id
}

resource "google_compute_global_forwarding_rule" "http" {
  count                 = local.waf
  name                  = "${var.name}-http"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  ip_address            = google_compute_global_address.edge[0].id
  port_range            = "80"
  target                = google_compute_target_http_proxy.redirect[0].id
}
