terraform {
  required_version = ">= 1.10" # needed for S3 state locking without DynamoDB

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.75"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.8"
    }
  }

  # Bucket name is passed at init time (see README), so the account ID
  # isn't hard-coded here.
  backend "s3" {
    key          = "costco-stock-checker/terraform.tfstate"
    region       = "us-east-2"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project   = "costco-stock-checker"
      ManagedBy = "terraform"
    }
  }
}

data "aws_caller_identity" "current" {}
