#!/usr/bin/env sh
set -eu

OUT_DIR="${1:-certificates/dev}"
mkdir -p "$OUT_DIR"

openssl req -x509 -newkey rsa:4096 -nodes -days 365 \
  -keyout "$OUT_DIR/ca.key" \
  -out "$OUT_DIR/ca.crt" \
  -subj "/CN=AURA Development CA"

openssl req -newkey rsa:4096 -nodes \
  -keyout "$OUT_DIR/server.key" \
  -out "$OUT_DIR/server.csr" \
  -subj "/CN=localhost"

openssl x509 -req -in "$OUT_DIR/server.csr" \
  -CA "$OUT_DIR/ca.crt" \
  -CAkey "$OUT_DIR/ca.key" \
  -CAcreateserial \
  -out "$OUT_DIR/server.crt" \
  -days 365 \
  -sha256

openssl req -newkey rsa:4096 -nodes \
  -keyout "$OUT_DIR/client.key" \
  -out "$OUT_DIR/client.csr" \
  -subj "/CN=aura-dev-client"

openssl x509 -req -in "$OUT_DIR/client.csr" \
  -CA "$OUT_DIR/ca.crt" \
  -CAkey "$OUT_DIR/ca.key" \
  -CAcreateserial \
  -out "$OUT_DIR/client.crt" \
  -days 365 \
  -sha256

rm -f "$OUT_DIR/server.csr" "$OUT_DIR/client.csr" "$OUT_DIR/ca.srl"
printf 'Development certificates written to %s\n' "$OUT_DIR"
