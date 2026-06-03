# AURA Continuous Authentication Server

This repository contains the server-side continuous authentication component of
the AURA project, developed by David Monschein and the AURA project at the
Institute for Data-driven Software Systems (IDSS), Hochschule Karlsruhe.

The service accepts behavior embeddings from AURA clients, enrolls per-device
reference embeddings in Redis, evaluates incoming embeddings with PyTorch
classifiers, and can forward authentication distances to a Conym-compatible
privacy service. It can also persist raw experiment records in MongoDB so
experiments can be replayed later with privacy-preserving techniques.

## Privacy and Experiment Data

The `/persist` endpoint records pseudonymous raw experiment data, timestamps,
session identifiers, legitimacy labels, and duration metadata. This is intended
for reproducible experiment replay and later privacy-preserving analysis. In the
AURA work this replay capability is used in conjunction with techniques based on
homomorphic encryption; see the related IEEE Access paper:
https://doi.org/10.1109/ACCESS.2026.3694816.

Only pseudonymous identifiers are stored by the server. Study deployments remain
responsible for participant consent, data-governance requirements, and external
secret management.

## Repository Contents

- `app.py` - Flask API and request validation.
- `auth.py` - enrollment, model inference, score aggregation, and Conym updates.
- `storage.py` - Redis-backed embedding storage.
- `conym.py` - HTTP client for the Conym privacy service.
- `models/` - trained classifier weights and model definition.
- `certificates/` - certificate directory; generated and production credentials are ignored.

## Setup

Create a virtual environment and install the package:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
```

Copy `.env.example` to `.env` and adjust values for your environment. For local
development, start Redis and MongoDB:

```sh
docker compose up -d redis mongo
./scripts/generate-dev-certs.sh
```

Run the service:

```sh
set -a
. .env
set +a
python app.py
```

For development without mutual TLS, set `AURA_CERTIFICATE_BASED=false` and send
`deviceId`/`deviceSecret` values. Compute `deviceId` as the URL-safe SHA-256
digest of `deviceSecret`.

## Tests

```sh
pytest
```

The tests use dependency injection and do not require Redis, MongoDB, Conym, or
TLS certificates.

## Model Assets

The trained classifier weights in `models/*.pt` were trained using the
[BiDAlab/MobileB2C_BehavePassDB](https://github.com/BiDAlab/MobileB2C_BehavePassDB/)
dataset. The weights are distributed as part of this repository under the Apache
License 2.0 unless a downstream distribution adds a separate notice for
replacement models.

## Citation

When using this software in academic work, please cite the AURA project and the
related IEEE Access paper:

```bibtex
@ARTICLE{11525406,
  author={Monschein, David and Knecht, Markus and Samara, Mustafa Al and Peregrina, José Antonio and Piotrowski, Tim and Gohlke, Sascha and Bennis, Ismail and Azan, Wilfrid and Abouaissa, Abdelhafid and Garcia-de-Prado, Alfonso and Gilg, Marc and Neumann, Eva-Maria and Nochta, Zoltán and Ortiz, Guadalupe and Szilagyi, Ioan and Waldhorst, Oliver P. and Zirpins, Christian},
  journal={IEEE Access},
  title={A Privacy-Preserving Behavioral Authentication Framework for Public Transport Applications},
  year={2026},
  volume={14},
  number={},
  pages={81861-81884},
  keywords={Authentication;Modeling;Privacy;Federated learning;Training;Testing;Servers;Image sensors;Machine learning;Educational institutions;Behavioral authentication;behavioral biometrics;privacy-preserving machine learning;real-world deployment;federated learning;homomorphic encryption;authentication infrastructure},
  doi={10.1109/ACCESS.2026.3694816}
}
```

## License

This project is licensed under the Apache License 2.0. See `LICENSE` and
`NOTICE`.
