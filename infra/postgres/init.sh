#!/bin/bash
# infra/postgres/init.sh: tạo 4 CSDL, mỗi CSDL một role riêng (DR-01)
set -euo pipefail

create_db() {
  local name="$1" password="$2"
  psql -v ON_ERROR_STOP=1 --username postgres <<SQL
CREATE ROLE ${name} LOGIN PASSWORD '${password}';
CREATE DATABASE ${name} OWNER ${name};
REVOKE ALL ON DATABASE ${name} FROM PUBLIC;
SQL
}

create_db academic     "${DB_PASSWORD_ACADEMIC}"
create_db finance      "${DB_PASSWORD_FINANCE}"
create_db notification "${DB_PASSWORD_NOTIFICATION}"
create_db integration  "${DB_PASSWORD_INTEGRATION}"
