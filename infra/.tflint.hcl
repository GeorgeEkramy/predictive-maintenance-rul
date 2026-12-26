# tflint --chdir=aws --config="$PWD/.tflint.hcl"
plugin "terraform" {
  enabled = true
  preset  = "all"
}

# Files are split by concern, not into the three the standard module layout expects.
rule "terraform_standard_module_structure" {
  enabled = false
}

# prevent_destroy cannot follow a variable, so it would also block removing a demo. Deletion is guarded instead by
# var.deletion_protection (a management lock) and the key vault's purge protection.
rule "azurerm_resources_missing_prevent_destroy" {
  enabled = false
}

plugin "aws" {
  enabled = true
  version = "0.50.0"
  source  = "github.com/terraform-linters/tflint-ruleset-aws"
}

plugin "azurerm" {
  enabled = true
  version = "0.33.0"
  source  = "github.com/terraform-linters/tflint-ruleset-azurerm"
}

plugin "google" {
  enabled = true
  version = "0.41.0"
  source  = "github.com/terraform-linters/tflint-ruleset-google"
}
