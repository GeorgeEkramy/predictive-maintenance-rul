output "url" {
  description = "Where the console answers."
  value       = var.domain != "" ? "https://${var.domain}" : "https://${aws_lb.this.dns_name}"
}

output "load_balancer_dns_name" {
  description = "Point your domain's CNAME or alias record here."
  value       = aws_lb.this.dns_name
}

output "admin_password_secret_arn" {
  description = "Secrets Manager entry holding the first administrator's password."
  value       = aws_secretsmanager_secret.this["admin-password"].arn
}

output "log_group" {
  description = "CloudWatch log group of the application."
  value       = aws_cloudwatch_log_group.this["app"].name
}

output "alerts_topic_arn" {
  description = "Subscribe a pager or chat tool here."
  value       = aws_sns_topic.alerts.arn
}
