variable "name" {
  type        = string
  default     = "foresight"
  description = "Prefix of every resource name."
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,18}[a-z0-9]$", var.name))
    error_message = "Use 3-20 lower-case letters, digits or dashes: load balancer and cache names are derived from it."
  }
}

variable "environment" {
  type        = string
  default     = "demo"
  description = "Tag on every resource, to tell installations apart on the bill."
}

variable "region" {
  type        = string
  default     = "eu-central-1"
  description = "AWS region."
}

variable "certificate_arn" {
  type        = string
  description = "ACM certificate for HTTPS. Required: the session cookie is only sent over TLS."
  validation {
    condition     = startswith(var.certificate_arn, "arn:")
    error_message = "Give the ARN of a certificate from AWS Certificate Manager in the same region."
  }
}

variable "domain" {
  type        = string
  default     = ""
  description = "Your DNS name for the load balancer, added to the allowed hosts."
}

variable "api_image" {
  type        = string
  default     = "ghcr.io/georgeekramy/predictive-maintenance-rul-api:1.0.0"
  description = "API image. Pin a version or a @sha256 digest, never latest."
}

variable "web_image" {
  type        = string
  default     = "ghcr.io/georgeekramy/predictive-maintenance-rul-web:1.0.0"
  description = "Console image, same version as the API."
}

variable "demo" {
  type        = bool
  default     = false
  description = "Let visitors enter a shared demo account without a password."
}

variable "signup" {
  type        = bool
  default     = false
  description = "Let anyone create an account; each account sees only its own records."
}

variable "vpc_cidr" {
  type        = string
  default     = "10.20.0.0/16"
  description = "Address range of the private network."
  validation {
    condition     = can(cidrsubnet(var.vpc_cidr, 8, 11))
    error_message = "Give an IPv4 range such as 10.20.0.0/16, large enough to hold /24 subnets."
  }
}

variable "allowed_cidr" {
  type        = string
  default     = "0.0.0.0/0"
  description = "Who may reach the console. Narrow this to an office or VPN range where possible."
  validation {
    condition     = can(cidrhost(var.allowed_cidr, 0))
    error_message = "Give an IPv4 range such as 203.0.113.0/24."
  }
}

variable "min_replicas" {
  type        = number
  default     = 2
  description = "Tasks that always run."
  validation {
    condition     = var.min_replicas >= 1
    error_message = "At least one task must run."
  }
}

variable "max_replicas" {
  type        = number
  default     = 6
  description = "Most tasks autoscaling may start."
  validation {
    condition     = var.max_replicas >= var.min_replicas
    error_message = "max_replicas cannot be smaller than min_replicas."
  }
}

variable "db_instance_class" {
  type        = string
  default     = "db.t4g.micro"
  description = "RDS instance class."
}

variable "performance_insights" {
  type        = bool
  default     = false
  description = "RDS Performance Insights. Not available on the micro and small burstable classes."
}

variable "redis_node_type" {
  type        = string
  default     = "cache.t4g.micro"
  description = "ElastiCache node type."
}

variable "high_availability" {
  type        = bool
  default     = false
  description = "A standby database, a second cache node and a NAT gateway per zone. Roughly doubles those costs."
}

variable "deletion_protection" {
  type        = bool
  default     = true
  description = "Refuse to delete the database and load balancer. Turn off before destroying a demo."
}

variable "enable_waf" {
  type        = bool
  default     = true
  description = "AWS WAF in front of the load balancer: OWASP rules, known bad inputs and a rate limit per address."
}

variable "waf_requests_per_5_minutes" {
  type        = number
  default     = 2000
  description = "Requests one address may make in five minutes before the firewall blocks it."
  validation {
    condition     = var.waf_requests_per_5_minutes >= 100
    error_message = "AWS WAF rate limits start at 100."
  }
}

variable "log_retention_days" {
  type        = number
  default     = 365
  description = "How long application, network and firewall logs are kept."
  validation {
    condition     = contains([30, 60, 90, 180, 365, 400, 731], var.log_retention_days)
    error_message = "Use 30, 60, 90, 180, 365, 400 or 731 days."
  }
}

variable "alert_email" {
  type        = string
  default     = ""
  description = "Receives alarms. AWS sends a confirmation link first."
}

variable "secrets_version" {
  type        = number
  default     = 1
  description = "Raise by one to replace every generated password and key and restart the tasks."
  validation {
    condition     = var.secrets_version >= 1
    error_message = "Versions start at 1."
  }
}
