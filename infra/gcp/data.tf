# PostgreSQL for records, Redis for the rate-limit counters the instances share. Both are reached over TLS on
# private addresses.

# Cloud SQL keeps a deleted instance's name reserved for a week, so each installation gets its own.
resource "random_id" "database" {
  byte_length = 3
}

resource "google_sql_database_instance" "this" {
  #checkov:skip=CKV_GCP_79:Same PostgreSQL major as the other clouds and the one CI tests against.
  #checkov:skip=CKV2_GCP_13:Slow statements are logged through log_min_duration_statement; logging every one is noise.
  name                = "${var.name}-${random_id.database.hex}"
  database_version    = "POSTGRES_17"
  deletion_protection = var.deletion_protection
  depends_on          = [google_service_networking_connection.this]

  settings {
    tier                        = var.db_tier
    edition                     = "ENTERPRISE"
    availability_type           = var.high_availability ? "REGIONAL" : "ZONAL"
    disk_autoresize             = true
    deletion_protection_enabled = var.deletion_protection

    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.this.id
      ssl_mode        = "ENCRYPTED_ONLY"
    }
    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
      transaction_log_retention_days = 7
      backup_retention_settings { retained_backups = 7 }
    }
    insights_config { query_insights_enabled = true }
    maintenance_window {
      day  = 7
      hour = 3
    }

    # one block each, so that policy scanners can read them
    database_flags {
      name  = "cloudsql.enable_pgaudit"
      value = "on"
    }
    database_flags {
      name  = "pgaudit.log"
      value = "ddl,role"
    }
    database_flags {
      name  = "log_checkpoints"
      value = "on"
    }
    database_flags {
      name  = "log_connections"
      value = "on"
    }
    database_flags {
      name  = "log_disconnections"
      value = "on"
    }
    database_flags {
      name  = "log_hostname"
      value = "on"
    }
    database_flags {
      name  = "log_lock_waits"
      value = "on"
    }
    database_flags {
      name  = "log_temp_files"
      value = "0"
    }
    database_flags {
      name  = "log_statement"
      value = "ddl"
    }
    database_flags {
      name  = "log_min_error_statement"
      value = "error"
    }
    database_flags {
      name  = "log_error_verbosity"
      value = "default"
    }
    database_flags {
      name  = "log_min_duration_statement" # off: it would log values; Query Insights shows slow queries
      value = "-1"
    }
  }
}

resource "google_sql_database" "this" {
  name     = "foresight"
  instance = google_sql_database_instance.this.name
}

resource "google_sql_user" "this" {
  name                = "foresight"
  instance            = google_sql_database_instance.this.name
  password_wo         = ephemeral.google_secret_manager_secret_version.database_password.secret_data
  password_wo_version = var.secrets_version
}

resource "google_redis_instance" "this" {
  name                    = var.name
  tier                    = var.high_availability ? "STANDARD_HA" : "BASIC"
  memory_size_gb          = 1
  redis_version           = "REDIS_7_2"
  authorized_network      = google_compute_network.this.id
  connect_mode            = "PRIVATE_SERVICE_ACCESS"
  auth_enabled            = true
  transit_encryption_mode = "SERVER_AUTHENTICATION"
  depends_on              = [google_service_networking_connection.this]
}
