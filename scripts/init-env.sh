#!/bin/bash
# scripts/init-env.sh: sinh .env với khóa ngẫu nhiên, không ghi đè nếu đã có
set -euo pipefail
[ -f .env ] && { echo ".env đã tồn tại"; exit 0; }
gen() { openssl rand -hex 16; }
cat > .env <<ENV
POSTGRES_PASSWORD=$(gen)
DB_PASSWORD_ACADEMIC=$(gen)
DB_PASSWORD_FINANCE=$(gen)
DB_PASSWORD_NOTIFICATION=$(gen)
DB_PASSWORD_INTEGRATION=$(gen)
RABBITMQ_ADMIN_PASSWORD=$(gen)
AMQP_PASSWORD_ACADEMIC=$(gen)
AMQP_PASSWORD_INTEGRATION=$(gen)
AMQP_PASSWORD_FINANCE=$(gen)
AMQP_PASSWORD_NOTIFICATION=$(gen)
JWT_SECRET=$(gen)
API_KEY_SERVICE=$(gen)
ENV
chmod 600 .env
echo ".env đã được tạo"
