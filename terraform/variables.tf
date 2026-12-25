variable "cloud_id" {
  description = "Идентификатор облака Yandex Cloud"
  type        = string
}

variable "folder_id" {
  description = "Идентификатор каталога Yandex Cloud"
  type        = string
}

variable "prefix" {
  description = "Единый префикс имён всех ресурсов"
  type        = string
  default     = "vvot14"
}

variable "zone" {
  description = "Зона доступности"
  type        = string
  default     = "ru-central1-a"
}

variable "image_tag" {
  description = "Тег образа приложения в Container Registry"
  type        = string
  default     = "v1"
}
