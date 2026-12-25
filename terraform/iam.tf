locals {
  name_prefix = var.prefix
}

# Сервисные аккаунты

resource "yandex_iam_service_account" "gw" {
  name      = "${local.name_prefix}-sa-gw"
  folder_id = var.folder_id
}

resource "yandex_iam_service_account" "web" {
  name      = "${local.name_prefix}-sa-web"
  folder_id = var.folder_id
}

resource "yandex_iam_service_account" "worker" {
  name      = "${local.name_prefix}-sa-worker"
  folder_id = var.folder_id
}

resource "yandex_iam_service_account" "trigger" {
  name      = "${local.name_prefix}-sa-trigger"
  folder_id = var.folder_id
}

# Роли

resource "yandex_resourcemanager_folder_iam_member" "gw_invoker" {
  folder_id = var.folder_id
  role      = "serverless.containers.invoker"
  member    = "serviceAccount:${yandex_iam_service_account.gw.id}"
}

resource "yandex_resourcemanager_folder_iam_member" "web_roles" {
  for_each = toset([
    "storage.editor",
    "ydb.editor",
    "ymq.writer",
    "lockbox.payloadViewer",
    "container-registry.images.puller",
  ])
  folder_id = var.folder_id
  role      = each.value
  member    = "serviceAccount:${yandex_iam_service_account.web.id}"
}

resource "yandex_resourcemanager_folder_iam_member" "worker_roles" {
  for_each = toset([
    "storage.editor",
    "ydb.editor",
    "ymq.admin",
    "lockbox.payloadViewer",
    "ai.languageModels.user",
    "ai.speechkit-stt.user",
    "container-registry.images.puller",
  ])
  folder_id = var.folder_id
  role      = each.value
  member    = "serviceAccount:${yandex_iam_service_account.worker.id}"
}

resource "yandex_resourcemanager_folder_iam_member" "trigger_roles" {
  for_each = toset([
    "serverless.containers.invoker",
    "ymq.reader",
  ])
  folder_id = var.folder_id
  role      = each.value
  member    = "serviceAccount:${yandex_iam_service_account.trigger.id}"
}

# Статический ключ для Object Storage и Message Queue

resource "yandex_iam_service_account_static_access_key" "worker" {
  service_account_id = yandex_iam_service_account.worker.id
  description        = "${local.name_prefix} worker S3 key"
}

resource "yandex_iam_service_account_static_access_key" "web" {
  service_account_id = yandex_iam_service_account.web.id
  description        = "${local.name_prefix} web S3 key"
}

# API-ключ для SpeechKit и AI Studio

resource "yandex_iam_service_account_api_key" "worker" {
  service_account_id = yandex_iam_service_account.worker.id
  description        = "${local.name_prefix} worker AI key"
  scopes = [
    "yc.ai.foundationModels.execute",
    "yc.ai.languageModels.execute",
    "yc.ai.speechkitStt.execute",
  ]
}

# Lockbox: секреты не попадают в plan/apply

resource "yandex_lockbox_secret" "app" {
  name      = "${local.name_prefix}-secrets"
  folder_id = var.folder_id
}

resource "yandex_lockbox_secret_version" "app" {
  secret_id = yandex_lockbox_secret.app.id

  entries {
    key        = "worker_access_key_id"
    text_value = yandex_iam_service_account_static_access_key.worker.access_key
  }
  entries {
    key        = "worker_secret_access_key"
    text_value = yandex_iam_service_account_static_access_key.worker.secret_key
  }
  entries {
    key        = "web_access_key_id"
    text_value = yandex_iam_service_account_static_access_key.web.access_key
  }
  entries {
    key        = "web_secret_access_key"
    text_value = yandex_iam_service_account_static_access_key.web.secret_key
  }
  entries {
    key        = "worker_api_key"
    text_value = yandex_iam_service_account_api_key.worker.secret_key
  }
}
