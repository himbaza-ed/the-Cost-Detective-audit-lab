module "budget" {
  source = "./modules/budget"

  limit_amount = var.budget_limit_usd
  alert_email  = var.budget_alert_email
}

module "tagging_policy" {
  source = "./modules/tagging-policy"

  manage_config_recorder          = var.manage_config_recorder
  launcher_trusted_principal_arns = var.launcher_trusted_principal_arns
  launcher_allowed_instance_types = var.launcher_allowed_instance_types
}
