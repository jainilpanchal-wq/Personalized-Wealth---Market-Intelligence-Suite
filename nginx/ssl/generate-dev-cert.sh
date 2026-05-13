#!/bin/bash
# Generate a self-signed TLS certificate for local development.
# DO NOT use in production — obtain a real certificate (e.g. Let's Encrypt).

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout "${SCRIPT_DIR}/key.pem" \
  -out "${SCRIPT_DIR}/cert.pem" \
  -subj "/C=US/ST=Dev/L=Dev/O=WealthIntelSuite/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"

echo "Self-signed certificate generated at ${SCRIPT_DIR}/cert.pem"
echo "Private key generated at ${SCRIPT_DIR}/key.pem"
echo "NOTE: This certificate is for development only."
