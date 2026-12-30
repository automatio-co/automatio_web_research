#!/usr/bin/env bash
# bench.sh <image tag>: a real ERPNext in a container named "bench", with this app installed on the site test.localhost.
# It expects MariaDB (root/root) on 3306 and Redis on 6379 of this machine.
set -euo pipefail
docker run -d --name bench --network host "frappe/erpnext:$1" sleep infinity
docker cp . bench:/home/frappe/frappe-bench/apps/automatio_web_research
docker exec -u root bench chown -R frappe:frappe apps/automatio_web_research
docker exec -i bench bash -euo pipefail <<'IN'
cat > sites/common_site_config.json <<'JSON'
{"db_host": "127.0.0.1", "redis_cache": "redis://127.0.0.1:6379/0", "redis_queue": "redis://127.0.0.1:6379/1", "redis_socketio": "redis://127.0.0.1:6379/1", "socketio_port": 9000}
JSON
env/bin/pip install -q -e apps/automatio_web_research || uv pip install -q --python env/bin/python -e apps/automatio_web_research
ls -1 apps > sites/apps.txt
env/bin/pip install -q "hypothesis" "responses" "freezegun" "unittest-xml-reporting" || uv pip install -q --python env/bin/python hypothesis responses freezegun unittest-xml-reporting
ln -sfn "$PWD/apps/automatio_web_research/automatio_web_research/public" sites/assets/automatio_web_research
bench new-site test.localhost --db-root-username root --db-root-password root --admin-password admin --mariadb-user-host-login-scope='%' --install-app erpnext
bench --site test.localhost install-app automatio_web_research
bench --site test.localhost set-config allow_tests true
bench --site test.localhost list-apps
IN
