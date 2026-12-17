# Runs the Lambda once a minute (the shortest schedule EventBridge allows).
# Each run checks twice, 30 seconds apart.
resource "aws_scheduler_schedule" "every_minute" {
  name                = "${var.name}-every-minute"
  schedule_expression = "rate(1 minute)"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_lambda_function.checker.arn
    role_arn = aws_iam_role.scheduler.arn

    retry_policy {
      maximum_retry_attempts = 0
    }
  }
}
