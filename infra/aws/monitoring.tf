# Alarms for the things that hurt users first: errors, slowness, unhealthy tasks and a full database.

resource "aws_sns_topic" "alerts" {
  name              = "${var.name}-alerts"
  kms_master_key_id = aws_kms_key.this.arn
}

resource "aws_sns_topic_subscription" "email" {
  count     = var.alert_email != "" ? 1 : 0
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

locals {
  balancer = { LoadBalancer = aws_lb.this.arn_suffix }
  database = { DBInstanceIdentifier = var.name }
  alarms = {
    server-errors = {
      namespace = "AWS/ApplicationELB", metric = "HTTPCode_Target_5XX_Count", statistic = "Sum", percentile = null
      above     = true, threshold = 10, dimensions = local.balancer
    }
    slow-responses = {
      namespace = "AWS/ApplicationELB", metric = "TargetResponseTime", statistic = null, percentile = "p95"
      above     = true, threshold = 1, dimensions = local.balancer
    }
    unhealthy-tasks = {
      namespace = "AWS/ApplicationELB", metric = "UnHealthyHostCount", statistic = "Maximum", percentile = null
      above     = true, threshold = 0, dimensions = merge(local.balancer, { TargetGroup = aws_lb_target_group.web.arn_suffix })
    }
    database-cpu = {
      namespace = "AWS/RDS", metric = "CPUUtilization", statistic = "Average", percentile = null
      above     = true, threshold = 80, dimensions = local.database
    }
    database-storage = {
      namespace = "AWS/RDS", metric = "FreeStorageSpace", statistic = "Minimum", percentile = null
      above     = false, threshold = 5 * 1024 * 1024 * 1024, dimensions = local.database
    }
  }
}

resource "aws_cloudwatch_metric_alarm" "this" {
  for_each            = local.alarms
  alarm_name          = "${var.name}-${each.key}"
  namespace           = each.value.namespace
  metric_name         = each.value.metric
  statistic           = each.value.statistic
  extended_statistic  = each.value.percentile
  comparison_operator = each.value.above ? "GreaterThanThreshold" : "LessThanThreshold"
  threshold           = each.value.threshold
  period              = 300
  evaluation_periods  = 2
  treat_missing_data  = "notBreaching"
  dimensions          = each.value.dimensions
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]
}
