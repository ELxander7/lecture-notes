# Генератор конспектов лекций

Веб-приложение, которое по публичной ссылке на видеозапись лекции на Яндекс Диске
формирует конспект лекции в формате PDF. Разворачивается в Yandex Cloud с помощью Terraform.

## Архитектура

Описание архитектуры, диаграммы компонентов и последовательностей — [ARCHITECTURE.md](ARCHITECTURE.md).

## Используемые сервисы Yandex Cloud

- Yandex API Gateway — публичная HTTPS-точка входа
- Yandex Serverless Containers — веб-слой и обработчик конвейера
- Yandex Container Registry — хранение образа приложения
- Yandex Object Storage — приватный бакет для видео, аудио, расшифровок и PDF
- Yandex Managed Service for YDB — состояние задач
- Yandex Message Queue — входная очередь и очередь стадий
- Yandex Lockbox — секреты (ключи доступа, API-ключ)
- Yandex Identity and Access Management — сервисные аккаунты и роли
- Yandex Resource Manager — облако и каталог
- Yandex SpeechKit — асинхронное распознавание речи
- Yandex AI Studio (Foundation Models) — формирование конспекта

## Предварительные требования

- Yandex Cloud CLI (`yc`), настроенный на каталог `vvotNN`
- Terraform >= 1.5
- Docker с buildx
- IAM-токен в переменной окружения `YC_TOKEN`

## Переменные

| Переменная | Описание | Пример |
|---|---|---|
| `cloud_id` | идентификатор облака | `b1g71e95h51okii30p25` |
| `folder_id` | идентификатор каталога | `b1gbo895v24j58pueb7u` |
| `prefix` | префикс имён всех ресурсов | `vvot14` |
| `zone` | зона доступности | `ru-central1-a` |
| `image_tag` | тег образа | `v1` |

## Развёртывание

```bash
cd terraform
export YC_TOKEN=$(yc iam create-token)
export TF_VAR_cloud_id=<cloud_id>
export TF_VAR_folder_id=<folder_id>
export TF_VAR_prefix=vvotNN

# 1. Создать реестр образов
terraform init
terraform apply -target=yandex_container_registry.registry

# 2. Собрать и загрузить образ
REGISTRY_ID=$(terraform output -raw registry_id)
cd ..
yc container registry configure-docker
docker buildx build --platform linux/amd64 --provenance=false --sbom=false \
  -t cr.yandex/$REGISTRY_ID/lecture-notes:v1 --push .

# 3. Создать остальные ресурсы
cd terraform
terraform apply
```

После `apply` адрес приложения:

```bash
terraform output -raw app_url
```

## Проверка

```bash
curl -s $(terraform output -raw app_url)/healthz
# {"status":"ok"}
```

Откройте `app_url` в браузере, введите название лекции и публичную ссылку на MP4-видео
на Яндекс Диске, нажмите «Создать конспект». Задача появится в списке `/jobs`.

## Удаление ресурсов

```bash
cd terraform
export YC_TOKEN=$(yc iam create-token)
terraform destroy
```

## Локальная разработка

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt pytest ruff black
pytest -q
ruff check .
black --check .
```
