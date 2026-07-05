#!/usr/bin/env bash
#
# Download a set of openly available test PDF materials and upload them into
# the running system through the documents API. Downloaded files are stored in
# a temporary directory that is removed on exit and never committed to git.
#
# Usage:
#   bash init.sh
#   ./init.sh      # on Unix with the executable bit set
#
# The documents API requires an authenticated user, so the script obtains a
# Bearer token before uploading. Provide credentials or a token via the
# environment; never hard-code real secrets.
#
# Environment:
#   API_URL            Base URL of the backend (default: http://localhost:8000)
#   INIT_ACCESS_TOKEN  Ready Bearer token; if set, it is used as-is
#   INIT_USERNAME      Username for register/login (default: init_loader)
#   INIT_PASSWORD      Password for register/login (default: init-password)

set -euo pipefail

API_URL="${API_URL:-http://localhost:8000}"
UPLOAD_ENDPOINT="${API_URL}/api/v1/documents/upload"
HEALTH_ENDPOINT="${API_URL}/health"
REGISTER_ENDPOINT="${API_URL}/api/v1/auth/register"
LOGIN_ENDPOINT="${API_URL}/api/v1/auth/login"

INIT_USERNAME="${INIT_USERNAME:-init_loader}"
INIT_PASSWORD="${INIT_PASSWORD:-init-password}"

TMP_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "${TMP_DIR}"
}
trap cleanup EXIT

# Ten openly available PDF materials used to seed the knowledge base.
URLS=(
  "https://arxiv.org/pdf/1706.03762"
  "https://arxiv.org/pdf/1810.04805"
  "https://arxiv.org/pdf/1512.03385"
  "https://arxiv.org/pdf/1406.2661"
  "https://arxiv.org/pdf/1409.1556"
  "https://arxiv.org/pdf/1502.03167"
  "https://arxiv.org/pdf/1412.6980"
  "https://arxiv.org/pdf/1311.2524"
  "https://arxiv.org/pdf/1505.04597"
  "https://arxiv.org/pdf/1301.3781"
)

echo "Проверка доступности backend по адресу ${HEALTH_ENDPOINT} ..."
if ! curl -fsS "${HEALTH_ENDPOINT}" >/dev/null; then
  echo "Ошибка: backend недоступен по адресу ${HEALTH_ENDPOINT}" >&2
  exit 1
fi
echo "Backend доступен."

# Obtain a Bearer token: use INIT_ACCESS_TOKEN if provided, otherwise register
# (ignoring an already-exists conflict) and log in with the configured user.
if [ -n "${INIT_ACCESS_TOKEN:-}" ]; then
  ACCESS_TOKEN="${INIT_ACCESS_TOKEN}"
  echo "Используется переданный токен доступа."
else
  echo "Получение токена доступа для пользователя '${INIT_USERNAME}' ..."
  register_body="$(printf '{"username":"%s","password":"%s"}' \
    "${INIT_USERNAME}" "${INIT_PASSWORD}")"
  register_code="$(curl -s -o /dev/null -w "%{http_code}" \
    -H "Content-Type: application/json" -d "${register_body}" \
    "${REGISTER_ENDPOINT}")"
  if [ "${register_code}" = "201" ]; then
    echo "Пользователь '${INIT_USERNAME}' создан."
  elif [ "${register_code}" = "409" ]; then
    echo "Пользователь '${INIT_USERNAME}' уже существует, выполняется вход."
  else
    echo "Ошибка регистрации пользователя, HTTP ${register_code}" >&2
    exit 1
  fi

  login_response="$(curl -s -H "Content-Type: application/json" \
    -d "${register_body}" "${LOGIN_ENDPOINT}")"
  ACCESS_TOKEN="$(printf '%s' "${login_response}" \
    | sed -n 's/.*"access_token"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p')"
  if [ -z "${ACCESS_TOKEN}" ]; then
    echo "Ошибка: не удалось получить токен доступа при входе." >&2
    exit 1
  fi
  echo "Токен доступа получен."
fi

index=1
for url in "${URLS[@]}"; do
  file_name="document_${index}.pdf"
  file_path="${TMP_DIR}/${file_name}"

  echo "[${index}/${#URLS[@]}] Скачивание ${url} ..."
  if ! curl -fsSL "${url}" -o "${file_path}"; then
    echo "Ошибка: не удалось скачать файл ${file_name} с ${url}" >&2
    exit 1
  fi

  # On MSYS/Git Bash the bundled curl expects a native Windows path for the
  # multipart upload; convert it when cygpath is available (no-op on Unix).
  upload_path="${file_path}"
  if command -v cygpath >/dev/null 2>&1; then
    upload_path="$(cygpath -w "${file_path}")"
  fi

  echo "[${index}/${#URLS[@]}] Загрузка ${file_name} в систему ..."
  if ! http_code="$(curl -s -o /dev/null -w "%{http_code}" \
    -H "Authorization: Bearer ${ACCESS_TOKEN}" \
    -F "file=@${upload_path};type=application/pdf" "${UPLOAD_ENDPOINT}")"; then
    echo "Ошибка соединения при загрузке: файл ${file_name}, источник ${url}" >&2
    exit 1
  fi

  if [ "${http_code}" != "200" ]; then
    echo "Ошибка загрузки: файл ${file_name}, источник ${url}, HTTP ${http_code}" >&2
    exit 1
  fi
  echo "[${index}/${#URLS[@]}] ${file_name}: успешно загружен и проиндексирован."

  index=$((index + 1))
done

echo "Готово. Загрузка тестовых документов завершена."
