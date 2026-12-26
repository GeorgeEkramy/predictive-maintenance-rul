# Alerts for the things that hurt users first: errors, slowness and a busy or full database.

resource "google_monitoring_notification_channel" "email" {
  count        = var.alert_email != "" ? 1 : 0
  display_name = "${var.name} alerts"
  type         = "email"
  labels       = { email_address = var.alert_email }
  depends_on   = [google_project_service.this]
}

locals {
  service_filter  = "resource.type = \"cloud_run_revision\" AND resource.labels.service_name = \"${var.name}\""
  database_filter = "resource.type = \"cloudsql_database\" AND resource.labels.database_id = \"${var.project}:${google_sql_database_instance.this.name}\""
  alerts = {
    server-errors = {
      filter    = "${local.service_filter} AND metric.type = \"run.googleapis.com/request_count\" AND metric.labels.response_code_class = \"5xx\""
      threshold = 10, aligner = "ALIGN_DELTA", reducer = "REDUCE_SUM"
    }
    slow-responses = {
      filter    = "${local.service_filter} AND metric.type = \"run.googleapis.com/request_latencies\""
      threshold = 1000, aligner = "ALIGN_DELTA", reducer = "REDUCE_PERCENTILE_95" # milliseconds
    }
    database-cpu = {
      filter    = "${local.database_filter} AND metric.type = \"cloudsql.googleapis.com/database/cpu/utilization\""
      threshold = 0.8, aligner = "ALIGN_MEAN", reducer = "REDUCE_MEAN"
    }
    database-space = {
      filter    = "${local.database_filter} AND metric.type = \"cloudsql.googleapis.com/database/disk/utilization\""
      threshold = 0.8, aligner = "ALIGN_MEAN", reducer = "REDUCE_MEAN"
    }
  }
}

resource "google_monitoring_alert_policy" "this" {
  for_each              = local.alerts
  display_name          = "${var.name}: ${each.key}"
  combiner              = "OR"
  notification_channels = google_monitoring_notification_channel.email[*].id

  conditions {
    display_name = each.key
    condition_threshold {
      filter          = each.value.filter
      comparison      = "COMPARISON_GT"
      threshold_value = each.value.threshold
      duration        = "300s"
      aggregations {
        alignment_period     = "300s"
        per_series_aligner   = each.value.aligner
        cross_series_reducer = each.value.reducer
      }
    }
  }
  depends_on = [google_project_service.this]
}
