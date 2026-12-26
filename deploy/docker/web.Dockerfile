FROM node:24-alpine@sha256:deb5d6677935319519001805859a80efb24b45a7e9e291f574809f3b938eba6f AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN npm run build

FROM nginx:1.30.9-alpine-slim@sha256:2192246648c6f5e77d39051cc572201eca0eb006a4bad0347eeab4768415b682
# Apply fixes released since the base image was built.
RUN apk upgrade --no-cache
COPY deploy/nginx/nginx.conf /etc/nginx/nginx.conf
# The template is rendered to /tmp so the root filesystem can stay read-only.
ENV API_UPSTREAM="api:8000 resolve" \
    TRUSTED_PROXY_CIDR=127.0.0.1/32 \
    EDGE_RATE=30r/s \
    REAL_IP_HEADER=X-Forwarded-For \
    FRONT_DOOR_ID=any \
    NGINX_ENVSUBST_OUTPUT_DIR=/tmp \
    NGINX_ENVSUBST_FILTER="^(API_UPSTREAM|TRUSTED_PROXY_CIDR|EDGE_RATE|REAL_IP_HEADER|FRONT_DOOR_ID)\$"
# The nginx user; numeric so orchestrators can verify it is not root.
USER 101:101
COPY deploy/nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY deploy/nginx/security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY --from=build /app/dist /usr/share/nginx/html
VOLUME ["/tmp"]
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=5s --retries=3 CMD ["wget", "-qO-", "http://127.0.0.1:8080/healthz"]
