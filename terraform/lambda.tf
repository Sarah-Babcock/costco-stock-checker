data "archive_file" "lambda" {
  type        = "zip"
  source_dir  = "${path.module}/../src"
  output_path = "${path.module}/build/lambda.zip"
  excludes    = ["**/__pycache__/**"]
}

resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/${var.name}"
  retention_in_days = 14
}

resource "aws_lambda_function" "checker" {
  function_name    = var.name
  description      = "Checks Costco stock and sends a Pushover alert when an item becomes available"
  role             = aws_iam_role.lambda.arn
  runtime          = "python3.13"
  architectures    = ["arm64"]
  handler          = "stock_checker.handler.lambda_handler"
  filename         = data.archive_file.lambda.output_path
  source_code_hash = data.archive_file.lambda.output_base64sha256
  memory_size      = 128
  # Two checks 30s apart plus request time; must finish before the next run starts.
  timeout = 55

  environment {
    variables = {
      PRODUCTS               = jsonencode(var.products)
      WAREHOUSE              = var.warehouse
      CLIENT_ID              = var.client_id
      TABLE_NAME             = aws_dynamodb_table.state.name
      PUSHOVER_TOKEN_PARAM   = var.pushover_token_param
      PUSHOVER_USER_PARAM    = var.pushover_user_param
      CHECKS_PER_RUN         = tostring(var.checks_per_run)
      CHECK_INTERVAL_SECONDS = "30"
    }
  }

  depends_on = [aws_cloudwatch_log_group.lambda]
}

# Don't retry failed runs: the next scheduled run is a minute away anyway,
# and retries would overlap with it.
resource "aws_lambda_function_event_invoke_config" "checker" {
  function_name          = aws_lambda_function.checker.function_name
  maximum_retry_attempts = 0
}
