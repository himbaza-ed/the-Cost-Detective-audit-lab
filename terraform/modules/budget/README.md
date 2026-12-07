# budget

A monthly AWS Budget that publishes to an SNS topic with an email subscription.

## What it creates

- `aws_budgets_budget`: monthly `COST` budget, `limit_amount` USD (default 50, per the brief).
- `aws_sns_topic` with a topic policy that lets `budgets.amazonaws.com` publish, restricted to this account (`aws:SourceAccount`).
- `aws_sns_topic_subscription`: email subscription to `alert_email`.

## Notifications

| Type | Fires when | Why |
|---|---|---|
| `FORECASTED` | forecast > 100% of the limit | The brief's requirement: warn before the money is spent |
| `ACTUAL` | actual spend > 80% of the limit | Early warning while there is still budget left to act on |
| `ACTUAL` | actual spend > 100% of the limit | Backstop if the forecast was wrong or unavailable |

AWS needs some usage history to forecast, so the forecast alert may not fire on a new account. The actual alert covers that gap.

## Inputs

| Name | Description | Default |
|---|---|---|
| `budget_name` | Budget name; the SNS topic is `<name>-alerts` | `cost-detective-monthly` |
| `limit_amount` | Monthly limit in USD | `50` |
| `alert_email` | Email to subscribe | required |
| `project_tag_filter` | Count only spend with this `Project` tag value (null = account-wide) | `null` |

## Outputs

| Name | Description |
|---|---|
| `budget_name` | Budget name |
| `sns_topic_arn` | SNS topic ARN |

## After apply

The email subscription stays `PendingConfirmation` until the recipient clicks the link in the AWS confirmation email. No alert is delivered before that.

## Notes

- The SNS topic is not KMS-encrypted: the AWS-managed `alias/aws/sns` key blocks the Budgets service from publishing, and the topic carries no sensitive data.
- By default the budget covers the whole account's spend, because the account is shared. Set `project_tag_filter` to count only spend tagged `Project = <value>`. The `Project` tag must first be activated as a cost allocation tag in the Billing console, and can take up to 24 hours to take effect; until then a filtered budget sees no spend.
