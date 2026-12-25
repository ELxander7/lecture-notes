resource "yandex_storage_bucket" "notes" {
  bucket        = "${local.name_prefix}-notes"
  folder_id     = var.folder_id
  force_destroy = true

  anonymous_access_flags {
    read        = false
    list        = false
    config_read = false
  }

  lifecycle_rule {
    id      = "expire-tmp"
    enabled = true
    filter {
      prefix = "tmp/"
    }

    expiration {
      days = 1
    }
  }
}
