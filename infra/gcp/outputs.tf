output "url" {
  description = "Where the console answers."
  value       = var.enable_waf ? "https://${var.domain}" : "https://${local.run_host}"
}

output "load_balancer_ip" {
  description = "With enable_waf, point your domain's A record here."
  value       = one(google_compute_global_address.edge[*].address)
}

output "admin_password_secret" {
  description = "Secret Manager entry holding the first administrator's password."
  value       = google_secret_manager_secret.this["admin-password"].id
}
