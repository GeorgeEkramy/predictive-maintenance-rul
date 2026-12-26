# `terraform test`: plans the whole stack against a mocked Google Cloud, so no account or credentials are needed.

mock_provider "google" {
  mock_data "google_project" {
    defaults = { number = "123456789012" }
  }
  mock_resource "google_redis_instance" {
    defaults = { host = "10.0.0.3", port = 6378, auth_string = "aaaaaaaaaaaaaaaaaaaaaaaa", server_ca_certs = [{ cert = "mock certificate" }] }
  }
  mock_resource "google_sql_database_instance" {
    defaults = { private_ip_address = "10.0.0.2" }
  }
  mock_resource "google_secret_manager_secret_version" {
    defaults = { version = "1" }
  }
  mock_resource "google_service_account" {
    defaults = { email = "app@test.iam.gserviceaccount.com", member = "serviceAccount:app@test.iam.gserviceaccount.com" }
  }
  mock_resource "google_compute_network" {
    defaults = { id = "projects/test-project/global/networks/test" }
  }
  mock_resource "google_compute_subnetwork" {
    defaults = { id = "projects/test-project/regions/europe-west1/subnetworks/test" }
  }
  mock_resource "google_compute_security_policy" {
    defaults = { id = "projects/test-project/global/securityPolicies/test" }
  }
  mock_resource "google_compute_region_network_endpoint_group" {
    defaults = { id = "projects/test-project/regions/europe-west1/networkEndpointGroups/test" }
  }
  mock_resource "google_compute_backend_service" {
    defaults = { id = "projects/test-project/global/backendServices/test" }
  }
  mock_resource "google_compute_global_address" {
    defaults = { id = "projects/test-project/global/addresses/test" }
  }
  mock_resource "google_compute_managed_ssl_certificate" {
    defaults = { id = "projects/test-project/global/sslCertificates/test" }
  }
  mock_resource "google_compute_ssl_policy" {
    defaults = { id = "projects/test-project/global/sslPolicies/test" }
  }
  mock_resource "google_compute_url_map" {
    defaults = { id = "projects/test-project/global/urlMaps/test" }
  }
  mock_resource "google_compute_target_https_proxy" {
    defaults = { id = "projects/test-project/global/targetHttpsProxies/test" }
  }
  mock_resource "google_compute_target_http_proxy" {
    defaults = { id = "projects/test-project/global/targetHttpProxies/test" }
  }
  mock_resource "google_secret_manager_secret" {
    defaults = { id = "projects/test-project/secrets/test" }
  }
  mock_resource "google_monitoring_notification_channel" {
    defaults = { id = "projects/test-project/notificationChannels/1" }
  }
  mock_ephemeral "google_secret_manager_secret_version" {
    defaults = { secret_data = "aaaaaaaaaaaaaaaaaaaaaaaa" }
  }
}

variables {
  project = "test-project"
}

run "data_has_no_public_address_and_no_password_is_in_the_state" {
  command = plan

  assert {
    condition     = google_sql_database_instance.this.settings[0].ip_configuration[0].ipv4_enabled == false
    error_message = "The database must have no public address."
  }
  assert {
    condition     = google_sql_database_instance.this.settings[0].ip_configuration[0].ssl_mode == "ENCRYPTED_ONLY" && google_redis_instance.this.transit_encryption_mode == "SERVER_AUTHENTICATION"
    error_message = "Database and cache traffic must be encrypted."
  }
  assert {
    condition     = google_sql_user.this.password == null && google_secret_manager_secret_version.database_url.secret_data == null
    error_message = "Passwords must be written with write-only arguments only."
  }
  assert {
    condition     = google_cloud_run_v2_service.this.ingress == "INGRESS_TRAFFIC_ALL" && length(google_compute_security_policy.this) == 0
    error_message = "Without the firewall the service is served directly."
  }
}

run "behind_the_firewall_only_the_load_balancer_gets_in" {
  command = plan

  variables {
    enable_waf = true
    domain     = "foresight.example.com"
  }

  assert {
    condition     = google_cloud_run_v2_service.this.ingress == "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"
    error_message = "Nothing may reach the service around the firewall."
  }
  assert {
    condition     = contains(google_compute_backend_service.this[0].custom_request_headers, "X-Client-IP:{client_ip_address}")
    error_message = "The proxy needs the visitor's address, or everyone shares one rate limit."
  }
}

run "the_firewall_needs_a_domain" {
  command = plan

  variables {
    enable_waf = true
  }

  expect_failures = [var.enable_waf]
}

run "high_availability_adds_standbys" {
  command = plan

  variables {
    high_availability = true
  }

  assert {
    condition     = google_sql_database_instance.this.settings[0].availability_type == "REGIONAL" && google_redis_instance.this.tier == "STANDARD_HA"
    error_message = "Database and cache must each have a standby."
  }
}

# Applying against the mock walks the whole dependency graph, including writing and reading back the secrets.
run "the_whole_stack_applies" {
  command = apply

  variables {
    enable_waf = true
    domain     = "foresight.example.com"
  }

  assert {
    condition     = output.url == "https://foresight.example.com"
    error_message = "The stack must report where it answers."
  }
}
