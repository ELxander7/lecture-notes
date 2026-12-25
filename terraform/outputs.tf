output "app_url" {
  description = "Публичный URL веб-приложения"
  value       = "https://${yandex_api_gateway.gw.domain}"
}

output "bucket_name" {
  value = yandex_storage_bucket.notes.bucket
}

output "registry_id" {
  value = yandex_container_registry.registry.id
}

output "image_url" {
  value = local.image_url
}

output "ydb_endpoint" {
  value = yandex_ydb_database_serverless.jobs.ydb_full_endpoint
}
