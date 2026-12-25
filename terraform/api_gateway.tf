resource "yandex_api_gateway" "gw" {
  name      = "${local.name_prefix}-gw"
  folder_id = var.folder_id

  spec = templatefile("${path.module}/api.yaml.tftpl", {
    prefix             = local.name_prefix
    container_id       = yandex_serverless_container.web.id
    service_account_id = yandex_iam_service_account.gw.id
  })
}
