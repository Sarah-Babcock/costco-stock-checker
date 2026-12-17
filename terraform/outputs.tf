output "lambda_function_name" {
  value = aws_lambda_function.checker.function_name
}

output "github_plan_role_arn" {
  value = aws_iam_role.github_plan.arn
}

output "github_apply_role_arn" {
  value = aws_iam_role.github_apply.arn
}

output "alarm_topic_arn" {
  value = aws_sns_topic.alarms.arn
}
