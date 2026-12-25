resource "yandex_message_queue" "jobs_in" {
  name                       = "${local.name_prefix}-jobs-in"
  visibility_timeout_seconds = 600
  receive_wait_time_seconds  = 20
  message_retention_seconds  = 1209600

  access_key = yandex_iam_service_account_static_access_key.worker.access_key
  secret_key = yandex_iam_service_account_static_access_key.worker.secret_key

  depends_on = [
    yandex_resourcemanager_folder_iam_member.worker_roles,
    yandex_iam_service_account_static_access_key.worker,
  ]
}

resource "yandex_message_queue" "jobs_stages" {
  name                       = "${local.name_prefix}-jobs-stages"
  visibility_timeout_seconds = 600
  receive_wait_time_seconds  = 20
  message_retention_seconds  = 1209600

  access_key = yandex_iam_service_account_static_access_key.worker.access_key
  secret_key = yandex_iam_service_account_static_access_key.worker.secret_key

  depends_on = [
    yandex_resourcemanager_folder_iam_member.worker_roles,
    yandex_iam_service_account_static_access_key.worker,
  ]
}
