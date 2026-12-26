terraform {
  required_version = ">= 1.11" # write-only arguments keep secrets out of state

  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 6.75" }
    random = { source = "hashicorp/random", version = "~> 3.9" }
  }

  # Encrypted, locked, shared state. Settings per environment: `terraform init -backend-config=backend.hcl`.
  backend "s3" {}
}

provider "aws" {
  region = var.region
  default_tags {
    tags = { project = var.name, environment = var.environment, managed_by = "terraform" }
  }
}
