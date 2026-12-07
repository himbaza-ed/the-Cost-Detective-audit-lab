module "budget" {
  source = "./modules/budget"

  limit_amount       = var.budget_limit_usd
  alert_email        = var.budget_alert_email
  project_tag_filter = var.budget_filter_by_project ? var.project_name : null
}

module "tagging_policy" {
  source = "./modules/tagging-policy"

  manage_config_recorder          = var.manage_config_recorder
  launcher_trusted_principal_arns = var.launcher_trusted_principal_arns
  launcher_allowed_instance_types = var.launcher_allowed_instance_types
}

# Deliberate waste for the audit. Off unless deploy_zombie_assets = true.
module "zombie_assets" {
  source = "./modules/zombie-assets"

  enabled = var.deploy_zombie_assets
}

# The cost-aware architecture: On-Demand base plus Spot.
module "asg_spot" {
  source = "./modules/asg-spot"
}
