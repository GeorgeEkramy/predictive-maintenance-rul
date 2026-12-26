# Google Cloud: Cloud Run (console + API sidecar) -> Cloud SQL PostgreSQL and Memorystore, both on private
# addresses. Secrets live in Secret Manager. Optionally a load balancer with Cloud Armor in front (edge.tf).

data "google_project" "this" {
  project_id = var.project
}

resource "google_project_service" "this" {
  for_each = toset([
    "artifactregistry", "compute", "iam", "monitoring", "redis", "run", "secretmanager", "servicenetworking",
    "sqladmin",
  ])
  service            = "${each.key}.googleapis.com"
  disable_on_destroy = false
}
