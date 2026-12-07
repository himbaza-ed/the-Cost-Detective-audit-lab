output "budget_name" {
  description = "Name of the monthly cost budget."
  value       = aws_budgets_budget.monthly.name
}

output "sns_topic_arn" {
  description = "ARN of the SNS topic that receives budget alerts."
  value       = aws_sns_topic.budget_alerts.arn
}
