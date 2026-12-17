variable "region" {
  type    = string
  default = "us-east-2"
}

variable "name" {
  description = "Prefix for resource names."
  type        = string
  default     = "costco-stock-checker"
}

variable "products" {
  description = "Costco items to watch."
  type = list(object({
    item_number = string
    name        = string
    url         = string
  }))
  default = [
    {
      item_number = "2007501"
      name        = "Pokémon TCG 30th UPC 2-pack"
      url         = "https://www.costco.com/p/-/pokmon-tcg-30th-celebration-ultra-premium-collection-2-pack-day-night-bundle/4201063569"
    },
  ]
}

variable "warehouse" {
  description = "Costco warehouse number used for the inventory check."
  type        = string
  default     = "847"
}

variable "client_id" {
  description = "clientId Costco's inventory URL expects (from the site's own requests)."
  type        = string
  default     = "4900eb1f-0c10-4bd9-99c3-c59e6c1ecebf"
}

variable "checks_per_run" {
  description = "Checks per once-a-minute run. 2 = a check every 30 seconds."
  type        = number
  default     = 2
}

variable "alert_email" {
  description = "Email for 'checks are failing' alarms. Set in terraform.tfvars or TF_VAR_alert_email; kept out of the repo."
  type        = string
  sensitive   = true
}

variable "pushover_token_param" {
  description = "SSM SecureString parameter holding the Pushover API token (created outside Terraform so the secret never enters state)."
  type        = string
  default     = "/costco-stock-checker/pushover-api-token"
}

variable "pushover_user_param" {
  description = "SSM SecureString parameter holding the Pushover user key."
  type        = string
  default     = "/costco-stock-checker/pushover-user-key"
}

variable "github_oidc_subject_prefix" {
  description = <<-EOT
    Start of the "sub" claim in this repo's GitHub OIDC tokens. GitHub uses
    immutable owner and repo IDs, so a deleted-and-recreated repo with the
    same name can't assume these roles. Find it with:
    gh api repos/OWNER/REPO/actions/oidc/customization/sub --jq .sub_claim_prefix
  EOT
  type        = string
  default     = "repo:Sarah-Babcock@244632073/costco-stock-checker@1500919949"
}
