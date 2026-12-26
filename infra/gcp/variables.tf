variable "project" {
  type        = string
  description = "Google Cloud project ID to deploy into."
}

variable "name" {
  type        = string
  default     = "foresight"
  description = "Prefix of every resource name."
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,18}[a-z0-9]$", var.name))
    error_message = "Use 3-20 lower-case letters, digits or dashes: resource names are derived from it."
  }
}

variable "environment" {
  type        = string
  default     = "demo"
  description = "Label on every resource, to tell installations apart on the bill."
}

variable "region" {
  type        = string
  default     = "europe-west1"
  description = "Google Cloud region."
}

variable "domain" {
  type        = string
  default     = ""
  description = "Your own DNS name. Required with enable_waf, for the certificate."
}

variable "api_image" {
  type        = string
  default     = "georgeekramy/predictive-maintenance-rul-api:1.0.0"
  description = "Path on ghcr.io, pulled through an Artifact Registry mirror. Pin a version or digest."
}

variable "web_image" {
  type        = string
  default     = "georgeekramy/predictive-maintenance-rul-web:1.0.0"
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

variable "public" {
  type        = bool
  default     = true
  description = "Let anyone open the console. False requires Google IAM in front of the app's own sign-in."
}

variable "min_instances" {
  type        = number
  default     = 1
  description = "Instances that always run."
  validation {
    condition     = var.min_instances >= 0
    error_message = "Cannot be negative."
  }
}

variable "max_instances" {
  type        = number
  default     = 6
  description = "Most instances autoscaling may start."
  validation {
    condition     = var.max_instances >= max(var.min_instances, 1)
    error_message = "max_instances cannot be smaller than min_instances."
  }
}

variable "db_tier" {
  type        = string
  default     = "db-f1-micro"
  description = "Cloud SQL machine type."
}

variable "high_availability" {
  type        = bool
  default     = false
  description = "A standby database and cache in another zone."
}

variable "deletion_protection" {
  type        = bool
  default     = true
  description = "Refuse to delete the database and the service. Turn off before destroying a demo."
}

variable "enable_waf" {
  type        = bool
  default     = false
  description = "Global load balancer with Cloud Armor: OWASP rules and a rate limit. The service then only accepts it."
  validation {
    condition     = !var.enable_waf || var.domain != ""
    error_message = "The load balancer's certificate needs var.domain."
  }
}

variable "waf_requests_per_minute" {
  type        = number
  default     = 400
  description = "Requests one address may make in a minute before the firewall blocks it."
}

variable "alert_email" {
  type        = string
  default     = ""
  description = "Receives alerts."
}

variable "secrets_version" {
  type        = number
  default     = 1
  description = "Raise by one to replace every generated password and key and roll a new revision."
  validation {
    condition     = var.secrets_version >= 1
    error_message = "Versions start at 1."
  }
}
