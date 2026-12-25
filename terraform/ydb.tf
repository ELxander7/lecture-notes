resource "yandex_ydb_database_serverless" "jobs" {
  name      = "${local.name_prefix}-db"
  folder_id = var.folder_id
}
