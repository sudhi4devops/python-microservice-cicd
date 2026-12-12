# Python Microservice — Secure Container CI/CD (GitHub Actions → GHCR → GitOps)

![ci-cd](https://github.com/sudhi4devops/python-microservice-cicd/actions/workflows/ci-cd.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.12%20%7C%203.13-3776AB?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi)
![Docker](https://img.shields.io/badge/Docker-multi--stage-2496ED?logo=docker)

`orders-api` is a small FastAPI service. The point of the repo is the **delivery pipeline around it**: every
commit is linted, type-checked, tested, built into a hardened image, **scanned**, given an **SBOM**, **signed**
and then **promoted through GitOps** to the
[k8s-argocd-gitops](https://github.com/sudhi4devops/k8s-argocd-gitops) repo, where Argo CD deploys it to AKS.

## Pipeline

```mermaid
flowchart LR
  A[push / PR] --> T[test matrix py3.12/3.13<br/>ruff · mypy · pytest ≥90% coverage]
  T --> B[buildx image<br/>GHA layer cache]
  B --> S[smoke test<br/>read-only container]
  S --> V[Trivy scan<br/>fail on CRITICAL]
  V --> SB[SBOM · SPDX]
  SB --> P{main or tag?}
  P -- yes --> R[push to GHCR<br/>sha · semver · latest + provenance]
  R --> C[cosign keyless sign]
  C --> G[bump image tag in<br/>k8s-argocd-gitops dev overlay]
  G --> AR[Argo CD syncs to AKS]
```

## What it shows

| Practice | Where |
|---|---|
| **Multi-stage Dockerfile**, non-root UID 10001, works with a **read-only root filesystem** | `Dockerfile` |
| Quality gates: **ruff**, format check, **mypy**, **coverage ≥ 90%** | `pyproject.toml`, `test` job |
| **Supply-chain security**: Trivy scan, SPDX **SBOM**, build **provenance**, **cosign** keyless signing | `build` job |
| Image tagging strategy: immutable `sha-xxxxxxx`, semver on `v*` tags, `latest` on main | `docker/metadata-action` |
| **GitOps promotion**: CI never touches the cluster; it commits a tag bump and Argo CD deploys | `update-gitops` job |
| Observability built in: **Prometheus metrics**, JSON logs, `/health` & `/ready` probes | `app/main.py` |
| Automated dependency updates for pip, Docker base image and Actions | `.github/dependabot.yml` |
| Concurrency control: superseded runs on the same branch are cancelled | `concurrency:` |

## API

| Method | Path | Description |
|---|---|---|
| GET | `/health`, `/ready` | Liveness / readiness probes |
| GET | `/metrics` | Prometheus metrics |
| GET | `/version` | Version, build and environment |
| POST | `/orders` | Create an order |
| GET | `/orders`, `/orders/{id}` | List / get orders |
| POST | `/orders/{id}/ship` · `/cancel` | Change status (409 if not pending) |
| DELETE | `/orders/{id}` | Delete a pending order (204; 409 if shipped/cancelled, 404 if unknown) |

## Run locally

```bash
make install test        # lint + tests
docker compose up --build
curl localhost:8000/health
```

## Enable GitOps promotion

Create a fine-grained token with *Contents: read & write* on `k8s-argocd-gitops` and save it as the
repository secret `GITOPS_TOKEN`. Without it the pipeline still builds, scans and publishes, and skips the
promotion step with a notice.

## License

MIT
