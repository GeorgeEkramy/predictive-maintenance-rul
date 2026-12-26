# ECS Fargate: each task runs the console (nginx) and the API side by side; autoscaling adds tasks under load.

locals {
  hosts       = compact([aws_lb.this.dns_name, var.domain, "localhost", "127.0.0.1"])
  app_secrets = { FORESIGHT_JWT_SECRET = "jwt-secret", FORESIGHT_ADMIN_PASSWORD = "admin-password", FORESIGHT_DATABASE_URL = "database-url", FORESIGHT_RATE_LIMIT_STORAGE = "redis-url" }
  logs = {
    for stream in ["web", "api"] : stream => {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.this["app"].name
        awslogs-region        = var.region
        awslogs-stream-prefix = stream
      }
    }
  }
  # Both containers: immutable filesystem, no Linux capabilities.
  hardened = {
    essential              = true
    readonlyRootFilesystem = true
    linuxParameters        = { capabilities = { drop = ["ALL"] }, initProcessEnabled = true }
    stopTimeout            = 30
  }
}

resource "aws_cloudwatch_log_group" "this" {
  for_each = {
    app  = "/ecs/${var.name}"
    flow = "/vpc/${var.name}"
    waf  = "aws-waf-logs-${var.name}" # the firewall requires this prefix
  }
  name              = each.value
  retention_in_days = var.log_retention_days
  kms_key_id        = aws_kms_key.this.arn
}

data "aws_iam_policy_document" "assume_ecs" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account]
    }
  }
}

resource "aws_iam_role" "execution" {
  name               = "${var.name}-execution"
  assume_role_policy = data.aws_iam_policy_document.assume_ecs.json
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "${local.arn}:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

data "aws_iam_policy_document" "secrets" {
  statement {
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [for key in values(local.app_secrets) : aws_secretsmanager_secret.this[key].arn]
  }
  statement {
    actions   = ["kms:Decrypt"]
    resources = [aws_kms_key.this.arn]
  }
}

resource "aws_iam_role_policy" "secrets" {
  name   = "read-app-secrets"
  role   = aws_iam_role.execution.id
  policy = data.aws_iam_policy_document.secrets.json
}

resource "aws_ecs_cluster" "this" {
  name = var.name
  setting {
    name  = "containerInsights"
    value = "enabled"
  }
}

resource "aws_ecs_task_definition" "this" {
  family                   = var.name
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 1024
  memory                   = 2048
  execution_role_arn       = aws_iam_role.execution.arn
  # No task role: the application calls no AWS API.

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "X86_64"
  }

  volume { name = "web-tmp" }
  volume { name = "api-tmp" }

  container_definitions = jsonencode([
    merge(local.hardened, {
      name             = "web"
      image            = var.web_image
      portMappings     = [{ containerPort = 8080, protocol = "tcp" }]
      mountPoints      = [{ sourceVolume = "web-tmp", containerPath = "/tmp" }]
      dependsOn        = [{ containerName = "api", condition = "HEALTHY" }]
      logConfiguration = local.logs["web"]
      environment = [
        { name = "API_UPSTREAM", value = "127.0.0.1:8000" },
        { name = "TRUSTED_PROXY_CIDR", value = var.vpc_cidr },
      ]
    }),
    merge(local.hardened, {
      name             = "api"
      image            = var.api_image
      mountPoints      = [{ sourceVolume = "api-tmp", containerPath = "/tmp" }]
      logConfiguration = local.logs["api"]
      environment = [
        { name = "FORESIGHT_ENVIRONMENT", value = "production" },
        { name = "FORESIGHT_ALLOWED_HOSTS", value = jsonencode(local.hosts) },
        { name = "FORESIGHT_CORS_ORIGINS", value = "[]" },
        { name = "FORESIGHT_DEMO", value = tostring(var.demo) },
        { name = "FORESIGHT_SIGNUP", value = tostring(var.signup) },
        { name = "FORWARDED_ALLOW_IPS", value = "127.0.0.1" },
        { name = "SECRETS_VERSION", value = tostring(var.secrets_version) }, # a new value restarts the tasks
      ]
      secrets = [for name, key in local.app_secrets : { name = name, valueFrom = aws_secretsmanager_secret.this[key].arn }]
      healthCheck = {
        command     = ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/readyz', timeout=4)"]
        interval    = 15
        retries     = 3
        startPeriod = 60
      }
    }),
  ])
}

resource "aws_ecs_service" "this" {
  name                               = var.name
  cluster                            = aws_ecs_cluster.this.id
  task_definition                    = aws_ecs_task_definition.this.arn
  desired_count                      = var.min_replicas
  launch_type                        = "FARGATE"
  availability_zone_rebalancing      = "ENABLED"
  deployment_minimum_healthy_percent = 100
  deployment_maximum_percent         = 200
  health_check_grace_period_seconds  = 90
  propagate_tags                     = "SERVICE"
  enable_execute_command             = false

  network_configuration {
    subnets          = aws_subnet.private[*].id
    security_groups  = [aws_security_group.app.id]
    assign_public_ip = false
  }
  load_balancer {
    target_group_arn = aws_lb_target_group.web.arn
    container_name   = "web"
    container_port   = 8080
  }
  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  lifecycle { ignore_changes = [desired_count] } # owned by autoscaling
  depends_on = [
    aws_lb_listener.https,
    aws_iam_role_policy.secrets,
    aws_secretsmanager_secret_version.jwt,
    aws_secretsmanager_secret_version.admin,
    aws_secretsmanager_secret_version.database_url,
    aws_secretsmanager_secret_version.redis_url,
  ]
}

resource "aws_appautoscaling_target" "this" {
  service_namespace  = "ecs"
  scalable_dimension = "ecs:service:DesiredCount"
  resource_id        = "service/${aws_ecs_cluster.this.name}/${aws_ecs_service.this.name}"
  min_capacity       = var.min_replicas
  max_capacity       = var.max_replicas
}

# Whichever of the three asks for more tasks wins.
resource "aws_appautoscaling_policy" "this" {
  for_each = {
    cpu      = { metric = "ECSServiceAverageCPUUtilization", target = 60, label = null }
    memory   = { metric = "ECSServiceAverageMemoryUtilization", target = 75, label = null }
    requests = { metric = "ALBRequestCountPerTarget", target = 1000, label = "${aws_lb.this.arn_suffix}/${aws_lb_target_group.web.arn_suffix}" }
  }
  name               = "${var.name}-${each.key}"
  policy_type        = "TargetTrackingScaling"
  service_namespace  = aws_appautoscaling_target.this.service_namespace
  scalable_dimension = aws_appautoscaling_target.this.scalable_dimension
  resource_id        = aws_appautoscaling_target.this.resource_id

  target_tracking_scaling_policy_configuration {
    predefined_metric_specification {
      predefined_metric_type = each.value.metric
      resource_label         = each.value.label
    }
    target_value       = each.value.target
    scale_in_cooldown  = 120
    scale_out_cooldown = 60
  }
}

# --- Network flow logs ------------------------------------------------------------------------------

data "aws_iam_policy_document" "assume_flow" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["vpc-flow-logs.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "flow" {
  statement {
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents", "logs:DescribeLogStreams"]
    resources = ["${aws_cloudwatch_log_group.this["flow"].arn}:*"]
  }
}

resource "aws_iam_role" "flow" {
  name               = "${var.name}-flow-logs"
  assume_role_policy = data.aws_iam_policy_document.assume_flow.json
}

resource "aws_iam_role_policy" "flow" {
  name   = "write-flow-logs"
  role   = aws_iam_role.flow.id
  policy = data.aws_iam_policy_document.flow.json
}

resource "aws_flow_log" "this" {
  vpc_id          = aws_vpc.this.id
  traffic_type    = "ALL"
  log_destination = aws_cloudwatch_log_group.this["flow"].arn
  iam_role_arn    = aws_iam_role.flow.arn
}
