#!/bin/bash
# Adjust nginx weights to shift traffic between blue and green.

set -euo pipefail

PRIMARY=${1:-blue}
SECONDARY=green

if [[ "$PRIMARY" == "green" ]]; then
    SECONDARY=blue
elif [[ "$PRIMARY" != "blue" ]]; then
    echo "Error: color must be 'blue' or 'green'"
    exit 1
fi

echo "Switching traffic: primary=$PRIMARY (weight 3), secondary=$SECONDARY (weight 1)"

cat > nginx.conf <<EOF
events {
    worker_connections 1024;
}

http {
    upstream recommender_backend {
        least_conn;
        server recommender-$PRIMARY:8080 weight=3 max_fails=3 fail_timeout=30s;
        server recommender-$SECONDARY:8080 weight=1 max_fails=3 fail_timeout=30s;
    }

    keepalive_timeout 65;
    keepalive_requests 100;

    server {
        listen 80;
        server_name _;

        access_log /var/log/nginx/access.log;
        error_log /var/log/nginx/error.log;

        location /nginx-health {
            access_log off;
            return 200 "healthy\n";
            add_header Content-Type text/plain;
        }

        location / {
            proxy_pass http://recommender_backend;
            proxy_http_version 1.1;
            proxy_set_header Host \$host;
            proxy_set_header X-Real-IP \$remote_addr;
            proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto \$scheme;
            proxy_connect_timeout 5s;
            proxy_send_timeout 60s;
            proxy_read_timeout 60s;
            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
        }
    }
}
EOF

echo "Reloading recommender-loadbalancer..."
docker cp nginx.conf recommender-loadbalancer:/tmp/nginx.conf
docker exec recommender-loadbalancer sh -c 'cat /tmp/nginx.conf > /etc/nginx/nginx.conf'
docker exec recommender-loadbalancer rm -f /tmp/nginx.conf
docker exec recommender-loadbalancer nginx -s reload >/dev/null 2>&1 || docker restart recommender-loadbalancer

sleep 2
if curl -fs http://localhost:8082/nginx-health >/dev/null 2>&1; then
    echo "Traffic switch complete."
else
    echo "Warning: load balancer health endpoint not responding yet."
fi
