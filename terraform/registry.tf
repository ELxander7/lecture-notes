resource "yandex_container_registry" "registry" {
  name      = "${local.name_prefix}-registry"
  folder_id = var.folder_id
}
