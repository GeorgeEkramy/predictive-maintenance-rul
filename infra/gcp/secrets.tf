# Passwords are generated as ephemeral values and written with write-only arguments, so they never enter the
# Terraform state or plan; Secret Manager is the only place that holds them. The one exception is the cache's AUTH
# string, which Google issues itself and reports back into the state.

locals {
  secret_names = {
    FORESIGHT_JWT_SECRET         = "jwt-secret"
    FORESIGHT_ADMIN_PASSWORD     = "admin-password" # gitleaks:allow - the secret's name, not its value
    FORESIGHT_DATABASE_URL       = "database-url"
    FORESIGHT_RATE_LIMIT_STORAGE = "redis-url"
  }
  # the Redis client checks the server against Google's certificate authority for this instance
  redis_ca_path = "/run/redis-ca/ca.pem"
  redis_url     = "rediss://:${google_redis_instance.this.auth_string}@${google_redis_instance.this.host}:${google_redis_instance.this.port}/0?ssl_ca_certs=${local.redis_ca_path}&ssl_check_hostname=false"
}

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

resource "google_secret_manager_secret" "this" {
  for_each  = toset(concat(values(local.secret_names), ["database-password", "redis-ca"]))
  secret_id = "${var.name}-${each.key}"
  replication {
    auto {}
  }
  depends_on = [google_project_service.this]
}

resource "google_secret_manager_secret_version" "jwt" {
  secret                 = google_secret_manager_secret.this["jwt-secret"].id
  secret_data_wo         = ephemeral.random_password.jwt.result
  secret_data_wo_version = var.secrets_version
}

resource "google_secret_manager_secret_version" "admin" {
  secret                 = google_secret_manager_secret.this["admin-password"].id
  secret_data_wo         = ephemeral.random_password.admin.result
  secret_data_wo_version = var.secrets_version
}

resource "google_secret_manager_secret_version" "database_password" {
  secret                 = google_secret_manager_secret.this["database-password"].id
  secret_data_wo         = ephemeral.random_password.database.result
  secret_data_wo_version = var.secrets_version
}

ephemeral "google_secret_manager_secret_version" "database_password" {
  secret  = google_secret_manager_secret.this["database-password"].id
  version = google_secret_manager_secret_version.database_password.version # unknown until written
}

resource "google_secret_manager_secret_version" "database_url" {
  secret                 = google_secret_manager_secret.this["database-url"].id
  secret_data_wo         = "postgresql+psycopg://foresight:${ephemeral.google_secret_manager_secret_version.database_password.secret_data}@${google_sql_database_instance.this.private_ip_address}:5432/foresight?sslmode=require"
  secret_data_wo_version = var.secrets_version
  lifecycle {
    replace_triggered_by = [google_sql_database_instance.this.private_ip_address] # a new database, a new address
  }
}

resource "google_secret_manager_secret_version" "redis_url" {
  secret      = google_secret_manager_secret.this["redis-url"].id
  secret_data = local.redis_url
}

resource "google_secret_manager_secret_version" "redis_ca" {
  secret      = google_secret_manager_secret.this["redis-ca"].id
  secret_data = google_redis_instance.this.server_ca_certs[0].cert
}

resource "google_service_account" "app" {
  account_id   = "${var.name}-app"
  display_name = "Foresight console runtime (can only read its own secrets)"
}

resource "google_secret_manager_secret_iam_member" "app" {
  for_each  = toset(concat(values(local.secret_names), ["redis-ca"]))
  secret_id = google_secret_manager_secret.this[each.key].id
  role      = "roles/secretmanager.secretAccessor"
  member    = google_service_account.app.member
}
