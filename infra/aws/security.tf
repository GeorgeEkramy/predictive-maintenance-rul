# One customer-managed key, rotated yearly, encrypts logs, secrets, database, cache and alerts.

data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

locals {
  account = data.aws_caller_identity.current.account_id
  arn     = "arn:${data.aws_partition.current.partition}"
}

data "aws_iam_policy_document" "key" {
  # A key policy applies to its own key only, so "*" is that key.
  #checkov:skip=CKV_AWS_109:Key policy: the account administers its own key.
  #checkov:skip=CKV_AWS_111:Key policy: the account administers its own key.
  #checkov:skip=CKV_AWS_356:Key policy: "*" means this key.
  statement {
    sid       = "AccountAdministers"
    actions   = ["kms:*"]
    resources = ["*"]
    principals {
      type        = "AWS"
      identifiers = ["${local.arn}:iam::${local.account}:root"]
    }
  }
  statement {
    sid       = "CloudWatchLogs"
    actions   = ["kms:Encrypt*", "kms:Decrypt*", "kms:ReEncrypt*", "kms:GenerateDataKey*", "kms:Describe*"]
    resources = ["*"]
    principals {
      type        = "Service"
      identifiers = ["logs.${var.region}.amazonaws.com"]
    }
    condition {
      test     = "ArnLike"
      variable = "kms:EncryptionContext:aws:logs:arn"
      values   = ["${local.arn}:logs:${var.region}:${local.account}:log-group:*"]
    }
  }
  statement {
    sid       = "AlarmsPublishToTheEncryptedTopic"
    actions   = ["kms:Decrypt", "kms:GenerateDataKey*"]
    resources = ["*"]
    principals {
      type        = "Service"
      identifiers = ["cloudwatch.amazonaws.com"]
    }
  }
}

resource "aws_kms_key" "this" {
  description             = "${var.name}: data at rest"
  enable_key_rotation     = true
  deletion_window_in_days = var.deletion_protection ? 30 : 7
  policy                  = data.aws_iam_policy_document.key.json
}

resource "aws_kms_alias" "this" {
  name          = "alias/${var.name}"
  target_key_id = aws_kms_key.this.key_id
}

# --- Secrets ---------------------------------------------------------------------------------------
# Passwords are generated as ephemeral values and written with write-only arguments, so they never enter the
# Terraform state or plan. Secrets Manager is the only place that holds them; the database and cache read them back.

ephemeral "random_password" "jwt" {
  length  = 64
  special = false
}

ephemeral "random_password" "admin" {
  length  = 24
  special = false
}

ephemeral "random_password" "database" {
  length  = 32
  special = false
}

ephemeral "random_password" "redis" {
  length  = 32
  special = false
}

resource "aws_secretsmanager_secret" "this" {
  #checkov:skip=CKV2_AWS_57:The application reads secrets at start-up; rotate by raising secrets_version.
  for_each = toset([
    "jwt-secret", "admin-password", "database-password", "database-url", "redis-password", "redis-url",
  ])
  name                    = "${var.name}/${each.key}"
  kms_key_id              = aws_kms_key.this.arn
  recovery_window_in_days = var.deletion_protection ? 30 : 0
}

resource "aws_secretsmanager_secret_version" "jwt" {
  secret_id                = aws_secretsmanager_secret.this["jwt-secret"].id
  secret_string_wo         = ephemeral.random_password.jwt.result
  secret_string_wo_version = var.secrets_version
}

resource "aws_secretsmanager_secret_version" "admin" {
  secret_id                = aws_secretsmanager_secret.this["admin-password"].id
  secret_string_wo         = ephemeral.random_password.admin.result
  secret_string_wo_version = var.secrets_version
}

resource "aws_secretsmanager_secret_version" "database_password" {
  secret_id                = aws_secretsmanager_secret.this["database-password"].id
  secret_string_wo         = ephemeral.random_password.database.result
  secret_string_wo_version = var.secrets_version
}

resource "aws_secretsmanager_secret_version" "redis_password" {
  secret_id                = aws_secretsmanager_secret.this["redis-password"].id
  secret_string_wo         = ephemeral.random_password.redis.result
  secret_string_wo_version = var.secrets_version
}

ephemeral "aws_secretsmanager_secret_version" "database_password" {
  secret_id  = aws_secretsmanager_secret_version.database_password.secret_id
  version_id = aws_secretsmanager_secret_version.database_password.version_id
}

ephemeral "aws_secretsmanager_secret_version" "redis_password" {
  secret_id  = aws_secretsmanager_secret_version.redis_password.secret_id
  version_id = aws_secretsmanager_secret_version.redis_password.version_id
}

resource "aws_secretsmanager_secret_version" "database_url" {
  secret_id                = aws_secretsmanager_secret.this["database-url"].id
  secret_string_wo         = "postgresql+psycopg://foresight:${ephemeral.aws_secretsmanager_secret_version.database_password.secret_string}@${aws_db_instance.this.endpoint}/foresight?sslmode=require"
  secret_string_wo_version = var.secrets_version
  lifecycle {
    replace_triggered_by = [aws_db_instance.this.endpoint] # a new database has a new address
  }
}

resource "aws_secretsmanager_secret_version" "redis_url" {
  secret_id                = aws_secretsmanager_secret.this["redis-url"].id
  secret_string_wo         = "rediss://:${ephemeral.aws_secretsmanager_secret_version.redis_password.secret_string}@${aws_elasticache_replication_group.this.primary_endpoint_address}:6379"
  secret_string_wo_version = var.secrets_version
  lifecycle {
    replace_triggered_by = [aws_elasticache_replication_group.this.primary_endpoint_address]
  }
}
