locals {
  image_url = "cr.yandex/${yandex_container_registry.registry.id}/lecture-notes:${var.image_tag}"

  common_env = {
    YDB_ENDPOINT     = yandex_ydb_database_serverless.jobs.ydb_full_endpoint
    YDB_DATABASE     = yandex_ydb_database_serverless.jobs.database_path
    BUCKET_NAME      = yandex_storage_bucket.notes.bucket
    QUEUE_URL_IN     = "https://message-queue.api.cloud.yandex.net/${var.folder_id}/${yandex_message_queue.jobs_in.name}"
    QUEUE_URL_STAGES = "https://message-queue.api.cloud.yandex.net/${var.folder_id}/${yandex_message_queue.jobs_stages.name}"
    YC_FOLDER_ID     = var.folder_id
    LLM_MODEL        = "yandexgpt-lite"
  }
}

resource "yandex_serverless_container" "web" {
  name               = "${local.name_prefix}-web"
  folder_id          = var.folder_id
  memory             = 512
  cores              = 1
  concurrency        = 4
  execution_timeout  = "120s"
  service_account_id = yandex_iam_service_account.web.id

  image {
    url         = local.image_url
    environment = merge(local.common_env, { APP_MODULE = "app.main:create_app()" })
  }

  metadata_options {
    aws_v1_http_endpoint = 1
    gce_http_endpoint    = 1
  }

  secrets {
    id                   = yandex_lockbox_secret.app.id
    version_id           = yandex_lockbox_secret_version.app.id
    key                  = "web_access_key_id"
    environment_variable = "AWS_ACCESS_KEY_ID"
  }
  secrets {
    id                   = yandex_lockbox_secret.app.id
    version_id           = yandex_lockbox_secret_version.app.id
    key                  = "web_secret_access_key"
    environment_variable = "AWS_SECRET_ACCESS_KEY"
  }
}

resource "yandex_serverless_container" "worker" {
  name               = "${local.name_prefix}-worker"
  folder_id          = var.folder_id
  memory             = 1024
  cores              = 2
  concurrency        = 1
  execution_timeout  = "600s"
  service_account_id = yandex_iam_service_account.worker.id

  image {
    url         = local.image_url
    environment = merge(local.common_env, { APP_MODULE = "app.worker:create_app()" })
  }

  metadata_options {
    aws_v1_http_endpoint = 1
    gce_http_endpoint    = 1
  }

  secrets {
    id                   = yandex_lockbox_secret.app.id
    version_id           = yandex_lockbox_secret_version.app.id
    key                  = "worker_access_key_id"
    environment_variable = "AWS_ACCESS_KEY_ID"
  }
  secrets {
    id                   = yandex_lockbox_secret.app.id
    version_id           = yandex_lockbox_secret_version.app.id
    key                  = "worker_secret_access_key"
    environment_variable = "AWS_SECRET_ACCESS_KEY"
  }
  secrets {
    id                   = yandex_lockbox_secret.app.id
    version_id           = yandex_lockbox_secret_version.app.id
    key                  = "worker_api_key"
    environment_variable = "YC_API_KEY"
  }
}
