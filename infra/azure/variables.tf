variable "subscription_id" {
  type        = string
  description = "Azure subscription to deploy into."
}

variable "name" {
  type        = string
  default     = "foresight"
  description = "Prefix of every resource name."
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,12}[a-z0-9]$", var.name))
    error_message = "Use 3-14 lower-case letters, digits or dashes: resource names are derived from it."
  }
}

variable "environment" {
  type        = string
  default     = "demo"
  description = "Tag on every resource, to tell installations apart on the bill."
}

variable "location" {
  type        = string
  default     = "westeurope"
  description = "Azure region."
}

variable "domain" {
  type        = string
  default     = ""
  description = "Your own DNS name, added to the allowed hosts."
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

variable "min_replicas" {
  type        = number
  default     = 2
  description = "Replicas that always run."
  validation {
    condition     = var.min_replicas >= 1
    error_message = "At least one replica must run."
  }
}

variable "max_replicas" {
  type        = number
  default     = 6
  description = "Most replicas autoscaling may start."
  validation {
    condition     = var.max_replicas >= var.min_replicas
    error_message = "max_replicas cannot be smaller than min_replicas."
  }
}

variable "db_sku" {
  type        = string
  default     = "B_Standard_B1ms"
  description = "PostgreSQL size."
}

variable "redis_sku" {
  type        = string
  default     = "Balanced_B0"
  description = "Managed Redis size."
}

variable "high_availability" {
  type        = bool
  default     = false
  description = "A standby database and cache in another zone. Needs a non-burstable db_sku."
  validation {
    condition     = !var.high_availability || !startswith(var.db_sku, "B_")
    error_message = "Burstable database sizes (B_...) cannot have a standby: set db_sku to e.g. GP_Standard_D2ds_v5."
  }
}

variable "geo_redundant_backup" {
  type        = bool
  default     = false
  description = "Copy database backups to the paired region. Cannot be changed after creation."
}

variable "deletion_protection" {
  type        = bool
  default     = true
  description = "Lock the database against deletion from the portal or CLI."
}

variable "enable_waf" {
  type        = bool
  default     = false
  description = "Front Door Premium with managed OWASP rules in front; the app then has no public address."
}

variable "waf_requests_per_minute" {
  type        = number
  default     = 400
  description = "Requests one address may make in a minute before the firewall blocks it."
}

variable "deployer_ip_ranges" {
  type        = list(string)
  description = "Public addresses of the machines running Terraform, which write the secrets into Key Vault."
  validation {
    condition     = length(var.deployer_ip_ranges) > 0
    error_message = "Without your address, Terraform cannot write the secrets."
  }
}

variable "log_retention_days" {
  type        = number
  default     = 90
  description = "How long logs are kept."
  validation {
    condition     = var.log_retention_days >= 30 && var.log_retention_days <= 730
    error_message = "Use 30 to 730 days."
  }
}

variable "alert_email" {
  type        = string
  default     = ""
  description = "Receives alerts."
}

variable "secrets_version" {
  type        = number
  default     = 1
  description = "Raise by one to replace every generated password and key and restart the replicas."
  validation {
    condition     = var.secrets_version >= 1
    error_message = "Versions start at 1."
  }
}
