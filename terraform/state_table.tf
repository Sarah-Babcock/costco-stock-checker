# Remembers each item's last state (available/unavailable), so an alert goes
# out once when an item comes into stock instead of on every check.
resource "aws_dynamodb_table" "state" {
  name         = "${var.name}-state"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "item_number"

  attribute {
    name = "item_number"
    type = "S"
  }
}
