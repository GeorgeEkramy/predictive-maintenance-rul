# PostgreSQL for records, Redis for the rate-limit counters the tasks share.

resource "aws_db_subnet_group" "this" {
  name       = var.name
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_db_parameter_group" "this" {
  name_prefix = "${var.name}-pg17-"
  family      = "postgres17"

  parameter {
    name  = "rds.force_ssl" # refuse connections without TLS
    value = "1"
  }

  dynamic "parameter" {
    for_each = {
      "log_connections"            = "1"
      "log_disconnections"         = "1"
      "log_min_duration_statement" = "1000" # milliseconds: slow queries only
      # the statement, never its values: they can be personal data
      "log_parameter_max_length"          = "0"
      "log_parameter_max_length_on_error" = "0"
    }
    content {
      name  = parameter.key
      value = parameter.value
    }
  }

  lifecycle { create_before_destroy = true }
}

data "aws_iam_policy_document" "monitoring" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["monitoring.rds.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "monitoring" {
  name               = "${var.name}-rds-monitoring"
  assume_role_policy = data.aws_iam_policy_document.monitoring.json
}

resource "aws_iam_role_policy_attachment" "monitoring" {
  role       = aws_iam_role.monitoring.name
  policy_arn = "${local.arn}:iam::aws:policy/service-role/AmazonRDSEnhancedMonitoringRole"
}

# Performance Insights follows var.performance_insights: the small burstable classes do not support it.
#trivy:ignore:AVD-AWS-0133
resource "aws_db_instance" "this" {
  #checkov:skip=CKV_AWS_157:Multi-AZ follows var.high_availability.
  #checkov:skip=CKV_AWS_353:Performance Insights follows var.performance_insights; small classes do not support it.
  identifier                          = var.name
  engine                              = "postgres"
  engine_version                      = "17"
  instance_class                      = var.db_instance_class
  storage_type                        = "gp3"
  allocated_storage                   = 20
  max_allocated_storage               = 100
  db_name                             = "foresight"
  username                            = "foresight"
  password_wo                         = ephemeral.aws_secretsmanager_secret_version.database_password.secret_string
  password_wo_version                 = var.secrets_version
  iam_database_authentication_enabled = true
  db_subnet_group_name                = aws_db_subnet_group.this.name
  vpc_security_group_ids              = [aws_security_group.data.id]
  parameter_group_name                = aws_db_parameter_group.this.name
  publicly_accessible                 = false
  storage_encrypted                   = true
  kms_key_id                          = aws_kms_key.this.arn
  multi_az                            = var.high_availability
  backup_retention_period             = 7
  copy_tags_to_snapshot               = true
  deletion_protection                 = var.deletion_protection
  skip_final_snapshot                 = !var.deletion_protection
  final_snapshot_identifier           = var.deletion_protection ? "${var.name}-final" : null
  enabled_cloudwatch_logs_exports     = ["postgresql", "upgrade"]
  auto_minor_version_upgrade          = true
  monitoring_interval                 = 60
  monitoring_role_arn                 = aws_iam_role.monitoring.arn
  performance_insights_enabled        = var.performance_insights
  performance_insights_kms_key_id     = var.performance_insights ? aws_kms_key.this.arn : null

  depends_on = [aws_iam_role_policy_attachment.monitoring]
}

resource "aws_elasticache_subnet_group" "this" {
  name       = var.name
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_elasticache_replication_group" "this" {
  #checkov:skip=CKV_AWS_31:The token is set with the write-only auth_token_wo.
  #checkov:skip=CKV2_AWS_50:Failover follows var.high_availability. The counters are disposable, so no snapshots.
  replication_group_id       = var.name
  description                = "Rate-limit counters"
  engine                     = "redis"
  node_type                  = var.redis_node_type
  num_cache_clusters         = var.high_availability ? 2 : 1
  automatic_failover_enabled = var.high_availability
  multi_az_enabled           = var.high_availability
  subnet_group_name          = aws_elasticache_subnet_group.this.name
  security_group_ids         = [aws_security_group.data.id]
  at_rest_encryption_enabled = true
  kms_key_id                 = aws_kms_key.this.arn
  transit_encryption_enabled = true
  auth_token_wo              = ephemeral.aws_secretsmanager_secret_version.redis_password.secret_string
  auth_token_wo_version      = var.secrets_version
  auth_token_update_strategy = "ROTATE"
  auto_minor_version_upgrade = true
}
