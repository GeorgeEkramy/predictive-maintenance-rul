terraform {
  required_version = ">= 1.11" # write-only arguments keep secrets out of state

  required_providers {
    google = { source = "hashicorp/google", version = "~> 8.12" }
    random = { source = "hashicorp/random", version = "~> 3.9" }
  }

  # Encrypted, locked, shared state. Settings per environment: `terraform init -backend-config=backend.hcl`.
  backend "gcs" {}
}

provider "google" {
  project        = var.project
  region         = var.region
  default_labels = { app = var.name, environment = var.environment, managed_by = "terraform" }
}
