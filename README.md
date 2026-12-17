# Costco stock checker

Watches a Costco product and sends a phone alert, which repeats until acknowledged, the moment it comes into stock.

It started as a shell script on my Mac, run by launchd. That missed a restock because the laptop was closed: a sleeping Mac only checked every few minutes, and the alert fired while nobody could see it. This version runs in AWS, so it keeps checking whether my laptop is open or not.

## How it works

```
EventBridge Scheduler ──every minute──▶ Lambda (Python)
                                          │  checks twice, 30s apart
                                          ├─▶ Costco inventory URL
                                          ├─▶ DynamoDB (last known state)
                                          └─▶ Pushover emergency alert
                                               (only when an item becomes available)

Lambda Errors metric ──▶ CloudWatch alarm ──▶ SNS email
   (checks failing or not running for 5 minutes)
```

- **Alerts once per restock.** The last state is stored in DynamoDB. An alert goes out when an item changes to available, not on every check.
- **Alert first, then save state.** If the alert fails, the state isn't saved and the next check tries again. The worst case is a duplicate alert, never a missed one.
- **Failures are loud.** If Costco blocks the request, changes its reply, or returns "No Data Found" for a bad item number, the run fails. A CloudWatch alarm emails me. A missing heartbeat counts as a failure too.
- **Secrets stay out of code and Terraform state.** The Pushover keys live in SSM Parameter Store as SecureStrings. Terraform only references their names.

## Repo layout

| Path | Contents |
|---|---|
| `src/stock_checker/checker.py` | Alert rules, with no AWS or network code |
| `src/stock_checker/adapters.py` | Costco HTTP, DynamoDB, Pushover, SSM |
| `src/stock_checker/handler.py` | Lambda entry point |
| `tests/` | pytest, using fakes and real captured Costco replies |
| `terraform/` | All AWS infrastructure |
| `.github/workflows/` | CI/CD |

## CI/CD

- **Pull requests:** run the tests, then `terraform plan` with a **read-only** AWS role. The plan is posted as a PR comment.
- **Merges to `main`:** run the tests and `terraform plan`, then **wait for approval** in the `production` environment, then run `terraform apply`.
- **AWS access:** GitHub Actions logs in with **OIDC**, so there are no stored AWS keys. The apply role trusts only jobs in the `production` environment, which only `main` can deploy to.
- **Pinned actions:** third-party actions are pinned to commit SHAs.

## Setup (one-time)

```bash
# 1. Terraform state bucket
AWS_PROFILE=<profile> scripts/bootstrap-state-bucket.sh

# 2. Pushover secrets (kept out of Terraform)
aws ssm put-parameter --type SecureString --name /costco-stock-checker/pushover-api-token --value <token>
aws ssm put-parameter --type SecureString --name /costco-stock-checker/pushover-user-key  --value <user-key>

# 3. First deploy from a laptop (creates the GitHub OIDC roles CI uses)
cd terraform
cp terraform.tfvars.example terraform.tfvars   # set alert_email
terraform init -backend-config="bucket=costco-stock-checker-tfstate-<account-id>"
terraform apply
```

GitHub repo settings:
- **Variables:** `AWS_PLAN_ROLE_ARN`, `AWS_APPLY_ROLE_ARN`, `TF_STATE_BUCKET`
- **Secret:** `ALERT_EMAIL`
- **Environment:** `production`, with required reviewers and deployments limited to `main`

## Tests

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

## Cost

About $0 a month. Two checks a minute comes to about 43,000 Lambda runs a month, which is within the free tier. Pushover is a $5 one-time purchase.
