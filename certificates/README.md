# Certificates

Do not commit real CA, server, client, or Conym private keys to this directory.

For local development, generate throwaway certificates with:

```sh
./scripts/generate-dev-certs.sh
```

The generated files are ignored by Git. Production deployments should provision
certificates and private keys through their normal secret-management process and
point the `AURA_TLS_*` and `AURA_CONYM_*` environment variables at those files.
