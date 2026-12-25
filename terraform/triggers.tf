resource "yandex_function_trigger" "jobs_in" {
  name      = "${local.name_prefix}-trigger-in"
  folder_id = var.folder_id

  container {
    id                 = yandex_serverless_container.worker.id
    service_account_id = yandex_iam_service_account.trigger.id
  }

  message_queue {
    queue_id           = yandex_message_queue.jobs_in.arn
    service_account_id = yandex_iam_service_account.trigger.id
    batch_cutoff       = 1
    batch_size         = 1
  }
}

resource "yandex_function_trigger" "jobs_stages" {
  name      = "${local.name_prefix}-trigger-stages"
  folder_id = var.folder_id

  container {
    id                 = yandex_serverless_container.worker.id
    service_account_id = yandex_iam_service_account.trigger.id
  }

  message_queue {
    queue_id           = yandex_message_queue.jobs_stages.arn
    service_account_id = yandex_iam_service_account.trigger.id
    batch_cutoff       = 1
    batch_size         = 1
  }
}
