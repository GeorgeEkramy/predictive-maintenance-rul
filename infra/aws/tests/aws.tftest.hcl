# `terraform test`: plans the whole stack against a mocked AWS, so no account or credentials are needed.

mock_provider "aws" {
  mock_data "aws_availability_zones" {
    defaults = { names = ["eu-central-1a", "eu-central-1b", "eu-central-1c"] }
  }
  mock_data "aws_caller_identity" {
    defaults = { account_id = "123456789012" }
  }
  mock_data "aws_partition" {
    defaults = { partition = "aws" }
  }
  mock_data "aws_iam_policy_document" {
    defaults = { json = "{}" }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::123456789012:role/test" }
  }
  mock_resource "aws_kms_key" {
    defaults = { arn = "arn:aws:kms:eu-central-1:123456789012:key/test" }
  }
  mock_resource "aws_cloudwatch_log_group" {
    defaults = { arn = "arn:aws:logs:eu-central-1:123456789012:log-group:test" }
  }
  mock_resource "aws_lb" {
    defaults = { arn = "arn:aws:elasticloadbalancing:eu-central-1:123456789012:loadbalancer/app/test/1" }
  }
  mock_resource "aws_lb_target_group" {
    defaults = { arn = "arn:aws:elasticloadbalancing:eu-central-1:123456789012:targetgroup/test/1" }
  }
  mock_resource "aws_sns_topic" {
    defaults = { arn = "arn:aws:sns:eu-central-1:123456789012:test" }
  }
  mock_resource "aws_secretsmanager_secret" {
    defaults = { arn = "arn:aws:secretsmanager:eu-central-1:123456789012:secret:test" }
  }
  mock_resource "aws_s3_bucket" {
    defaults = { arn = "arn:aws:s3:::test" }
  }
  mock_resource "aws_wafv2_web_acl" {
    defaults = { arn = "arn:aws:wafv2:eu-central-1:123456789012:regional/webacl/test/1" }
  }
  mock_resource "aws_ecs_task_definition" {
    defaults = { arn = "arn:aws:ecs:eu-central-1:123456789012:task-definition/test:1" }
  }
  # the password the database and cache read back from Secrets Manager
  mock_ephemeral "aws_secretsmanager_secret_version" {
    defaults = { secret_string = "aaaaaaaaaaaaaaaaaaaaaaaa" }
  }
}

variables {
  certificate_arn = "arn:aws:acm:eu-central-1:123456789012:certificate/test"
}

run "nothing_but_the_load_balancer_is_public" {
  command = plan

  assert {
    condition     = aws_db_instance.this.publicly_accessible == false
    error_message = "The database must have no public address."
  }
  assert {
    condition     = aws_ecs_service.this.network_configuration[0].assign_public_ip == false
    error_message = "Tasks must have no public address."
  }
  assert {
    condition     = aws_s3_bucket_public_access_block.logs.block_public_policy && aws_s3_bucket_public_access_block.logs.restrict_public_buckets
    error_message = "The log bucket must never be public."
  }
}

run "data_is_encrypted_and_no_password_is_in_the_state" {
  command = plan

  assert {
    condition     = aws_db_instance.this.storage_encrypted && aws_elasticache_replication_group.this.transit_encryption_enabled
    error_message = "Database storage and cache traffic must be encrypted."
  }
  assert {
    condition     = aws_db_instance.this.password == null && aws_elasticache_replication_group.this.auth_token == null
    error_message = "Passwords must be written with write-only arguments only."
  }
  assert {
    condition     = aws_secretsmanager_secret_version.database_url.secret_string == null
    error_message = "Connection strings must be written with write-only arguments only."
  }
}

run "the_firewall_is_on_by_default" {
  command = plan

  assert {
    condition     = length(aws_wafv2_web_acl.this) == 1 && length(aws_wafv2_web_acl_association.this) == 1
    error_message = "The load balancer must sit behind the firewall."
  }
}

run "the_firewall_can_be_turned_off" {
  command = plan

  variables {
    enable_waf = false
  }

  assert {
    condition     = length(aws_wafv2_web_acl.this) == 0 && length(aws_wafv2_web_acl_logging_configuration.this) == 0
    error_message = "No firewall resources when it is off."
  }
}

run "high_availability_doubles_what_can_fail" {
  command = plan

  variables {
    high_availability = true
  }

  assert {
    condition     = aws_db_instance.this.multi_az && aws_elasticache_replication_group.this.num_cache_clusters == 2 && length(aws_nat_gateway.this) == 2
    error_message = "Database, cache and NAT must each have a second zone."
  }
}

run "impossible_settings_are_refused" {
  command = plan

  variables {
    min_replicas = 4
    max_replicas = 2
    name         = "Not A Name"
  }

  expect_failures = [var.max_replicas, var.name]
}

# Applying against the mock walks the whole dependency graph, including writing and reading back the secrets.
run "the_whole_stack_applies" {
  command = apply

  assert {
    condition     = output.url != ""
    error_message = "The stack must report where it answers."
  }
}
