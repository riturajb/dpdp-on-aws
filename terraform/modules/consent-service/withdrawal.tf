# Release 5: after a withdrawal, stop the processing everywhere it happens, and record each stop.
#
# What:        The consent function announces each withdrawal on an event bus. A rule sends it
#              to a queue; the stop worker (services/withdrawal/stop.py) takes each message and
#              stops the processing at every place the withdrawal plan names: a field in the
#              customers table, and each Data Processor, played here by one stand-in function
#              (services/processor_standin). A message whose stops do not all succeed is tried
#              again; after three tries it moves to the failed queue and waits there, visible,
#              until someone sends it again (tools/withdrawal_drill.py shows how).
# Why:         DPDP Act, Section 6(6): stop processing, and cause processors to stop, within a
#              reasonable time after a withdrawal. Section 8(1): the company answers for its
#              processors. Rule 6(1)(b): the worker can change one field in the customers table
#              and add records; nothing else. Rule 6(1)(c) and (e): every function logs to a
#              log group kept for a year.
# Changes AWS: Yes. One event bus and rule, two queues, two functions with their roles and log
#              groups. Charged by use: at this project's size, a few cents a month.

locals {
  bus          = "dpdp-consent-events"
  stop_name    = "dpdp-withdrawal-stop"
  standin_name = "dpdp-processor-standin"
  queue        = "dpdp-withdrawal-stops"
  customers    = "dpdp-customers" # created in Release 1 (model-company)
  r5           = { Release = "5" }
}

data "aws_dynamodb_table" "customers" {
  name = local.customers
}

# ---------------------------------------------------------------- the bus and the rule

resource "aws_cloudwatch_event_bus" "consent" {
  name = local.bus
  tags = local.r5
}

resource "aws_cloudwatch_event_rule" "withdrawn" {
  name           = "consent-withdrawn"
  description    = "Each withdrawal, to the stop queue (Section 6(6))"
  event_bus_name = aws_cloudwatch_event_bus.consent.name
  event_pattern = jsonencode({
    source        = ["fernleaf.consent"]
    "detail-type" = ["Consent withdrawn"]
  })
  tags = local.r5
}

resource "aws_cloudwatch_event_target" "to_queue" {
  rule           = aws_cloudwatch_event_rule.withdrawn.name
  event_bus_name = aws_cloudwatch_event_bus.consent.name
  arn            = aws_sqs_queue.stops.arn
}

# ---------------------------------------------------------------- the two queues

# Each message names a customer by her internal number, so both queues are personal data
# stores in the register, encrypted at rest with keys managed by SQS (Rule 6(1)(a)).
resource "aws_sqs_queue" "failed" {
  name                      = "${local.queue}-failed"
  message_retention_seconds = 1209600 # 14 days, the most SQS allows
  sqs_managed_sse_enabled   = true
  tags                      = merge(local.r5, { DataClass = "personal", RegisterStore = "withdrawal-queue-failed" })
}

resource "aws_sqs_queue" "stops" {
  name                       = local.queue
  message_retention_seconds  = 345600 # 4 days
  visibility_timeout_seconds = 60     # at least the worker's timeout; a failed try returns after a minute
  sqs_managed_sse_enabled    = true
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.failed.arn
    maxReceiveCount     = 3
  })
  tags = merge(local.r5, { DataClass = "personal", RegisterStore = "withdrawal-queue" })
}

# Only the failed queue may receive messages from the stop queue, and messages may be sent back.
resource "aws_sqs_queue_redrive_allow_policy" "failed" {
  queue_url = aws_sqs_queue.failed.id
  redrive_allow_policy = jsonencode({
    redrivePermission = "byQueue"
    sourceQueueArns   = [aws_sqs_queue.stops.arn]
  })
}

# Only this bus's rule may send messages to the stop queue.
resource "aws_sqs_queue_policy" "stops" {
  queue_url = aws_sqs_queue.stops.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "FromTheWithdrawalRuleOnly"
      Effect    = "Allow"
      Principal = { Service = "events.amazonaws.com" }
      Action    = "sqs:SendMessage"
      Resource  = aws_sqs_queue.stops.arn
      Condition = { ArnEquals = { "aws:SourceArn" = aws_cloudwatch_event_rule.withdrawn.arn } }
    }]
  })
}

# ---------------------------------------------------------------- code packages

data "archive_file" "stop" {
  type        = "zip"
  output_path = "${path.root}/.terraform/withdrawal-stop.zip"

  source {
    filename = "stop.py"
    content  = file("${path.module}/../../../services/withdrawal/stop.py")
  }

  source {
    filename = "consent_rules.py"
    content  = file("${path.module}/../../../services/consent/consent_rules.py")
  }

  source {
    filename = "withdrawal_plan.json"
    content  = file("${path.module}/../../../services/consent/withdrawal_plan.json")
  }
}

data "archive_file" "standin" {
  type        = "zip"
  output_path = "${path.root}/.terraform/processor-standin.zip"

  source {
    filename = "standin.py"
    content  = file("${path.module}/../../../services/processor_standin/standin.py")
  }
}

# ---------------------------------------------------------------- the processor stand-in

resource "aws_cloudwatch_log_group" "standin" {
  name              = "/aws/lambda/${local.standin_name}"
  retention_in_days = local.log_days
  tags              = local.r5
}

resource "aws_iam_role" "standin" {
  name        = local.standin_name
  description = "Processor stand-in (Release 5): writes its own log, nothing else"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
  tags = local.r5
}

resource "aws_iam_role_policy" "standin" {
  name = "write-own-log"
  role = aws_iam_role.standin.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid      = "WriteOwnLog"
      Effect   = "Allow"
      Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
      Resource = "${aws_cloudwatch_log_group.standin.arn}:*"
    }]
  })
}

resource "aws_lambda_function" "standin" {
  function_name    = local.standin_name
  description      = "Stand-in for Fernleaf's processors (Release 5): acknowledges an instruction to stop"
  role             = aws_iam_role.standin.arn
  runtime          = "python3.12"
  architectures    = ["arm64"]
  handler          = "standin.lambda_handler"
  filename         = data.archive_file.standin.output_path
  source_code_hash = data.archive_file.standin.output_base64sha256
  memory_size      = 128
  timeout          = 5

  # FAILING lists processors that do not answer. Only the fire drill changes it, and it always
  # puts it back to "none".
  environment {
    variables = { FAILING = "none" }
  }

  tags       = local.r5
  depends_on = [aws_cloudwatch_log_group.standin, aws_iam_role_policy.standin]
}

# ---------------------------------------------------------------- the stop worker

resource "aws_cloudwatch_log_group" "stop" {
  name              = "/aws/lambda/${local.stop_name}"
  retention_in_days = local.log_days
  tags              = local.r5
}

resource "aws_iam_role" "stop" {
  name        = local.stop_name
  description = "Stop worker (Release 5): stops processing after a withdrawal, adds stop records"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
  tags = local.r5
}

# Least privilege (Rule 6(1)(b)). In the customers table the worker may change one field,
# marketing_opt_in, and nothing else: the condition dynamodb:Attributes limits the update to
# that field and the key, and dynamodb:ReturnValues stops it reading the rest of the row back.
# It may add records but never change or delete them.
resource "aws_iam_role_policy" "stop" {
  name = "stop-processing-add-records"
  role = aws_iam_role.stop.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "TakeMessages"
        Effect   = "Allow"
        Action   = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"]
        Resource = aws_sqs_queue.stops.arn
      },
      {
        Sid      = "ReadAndAddLedgerRows"
        Effect   = "Allow"
        Action   = ["dynamodb:Query", "dynamodb:PutItem"]
        Resource = aws_dynamodb_table.ledger.arn
      },
      {
        Sid      = "AddLockedRecords"
        Effect   = "Allow"
        Action   = "s3:PutObject"
        Resource = "${aws_s3_bucket.this["records"].arn}/stops/*"
      },
      {
        Sid      = "SetTheMarketingFieldOnly"
        Effect   = "Allow"
        Action   = "dynamodb:UpdateItem"
        Resource = data.aws_dynamodb_table.customers.arn
        Condition = {
          "ForAllValues:StringEquals" = { "dynamodb:Attributes" = ["customer_id", "marketing_opt_in"] }
          "StringEqualsIfExists"      = { "dynamodb:ReturnValues" = ["NONE", "UPDATED_OLD", "UPDATED_NEW"] }
        }
      },
      {
        Sid      = "TellProcessors"
        Effect   = "Allow"
        Action   = "lambda:InvokeFunction"
        Resource = aws_lambda_function.standin.arn
      },
      {
        Sid      = "WriteOwnLog"
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${aws_cloudwatch_log_group.stop.arn}:*"
      },
    ]
  })
}

resource "aws_lambda_function" "stop" {
  function_name    = local.stop_name
  description      = "Stop worker (Release 5): stops processing after a withdrawal"
  role             = aws_iam_role.stop.arn
  runtime          = "python3.12"
  architectures    = ["arm64"]
  handler          = "stop.lambda_handler"
  filename         = data.archive_file.stop.output_path
  source_code_hash = data.archive_file.stop.output_base64sha256
  memory_size      = 256
  timeout          = 30

  environment {
    variables = {
      RECORDS_BUCKET   = aws_s3_bucket.this["records"].bucket
      LEDGER_TABLE     = aws_dynamodb_table.ledger.name
      CUSTOMERS_TABLE  = data.aws_dynamodb_table.customers.name
      STANDIN_FUNCTION = aws_lambda_function.standin.function_name
    }
  }

  tags       = local.r5
  depends_on = [aws_cloudwatch_log_group.stop, aws_iam_role_policy.stop]
}

# One message at a time; a message whose stops did not all succeed is reported back on its own
# (ReportBatchItemFailures), so it returns to the queue and is tried again.
resource "aws_lambda_event_source_mapping" "stops" {
  event_source_arn        = aws_sqs_queue.stops.arn
  function_name           = aws_lambda_function.stop.arn
  batch_size              = 1
  function_response_types = ["ReportBatchItemFailures"]
}
