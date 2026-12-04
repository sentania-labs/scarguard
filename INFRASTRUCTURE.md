# ScarGuard: Infrastructure

The active Caddyfile generator (`config/caddy_config.py`, run by
`config/caddy-entrypoint.sh`) reads `system.uploads.model_mb` and
`system.uploads.dataset_mb` and applies Caddy `request_body max_size` caps,
including 1 MiB multipart envelope allowance; out-of-range or non-numeric
values fall back to the 500 MiB default, also in the HTTP-only fallback config.
Other paths have a 1 MiB request cap. The reference template mirrors defaults;
changing only the template has no runtime effect. Application counters enforce
actual received bytes independently of Content-Length. Large uploads need
disk-backed temporary storage plus destination capacity (roughly two file
copies); `/tmp` on tmpfs uses RAM. Proxy config reload may briefly retain the
previous cap. A local-only probe of the generated artifact using upstream
SHA512-verified Caddy 2.10.2 returned 413 for oversized declared-length and
chunked bodies and 200 for an allowed body. No deployment, Docker execution,
or device operations were run.

Doc last verified: 2026-09-09

## Repository Structure

```
scarguard/
├── docker-compose.yml
├── docker-compose.gpu.yml           # NVIDIA Container Runtime override
├── BENCHMARKS.md
├── setup.sh
├── pyproject.toml
├── .env.example
├── config/
│   ├── scarguard.example.yml
│   ├── Caddyfile.template           # REFERENCE ONLY - active Caddyfile is rendered by caddy_config.py
│   ├── caddy_config.py              # Validates tls/* (shared/tls_safety.py), renders the Caddyfile, `caddy validate` before atomic reload
│   └── caddy-entrypoint.sh          # Generates the Caddyfile at start, polls scarguard.yml and calls caddy_config.py reload
├── services/
│   ├── detector/                    # RTSP ingestion + YOLO inference
│   │   ├── Dockerfile               # Jetson/L4T (ARM64)
│   │   ├── Dockerfile.x86           # x86 CUDA+CPU (PYTORCH_TAG build arg)
│   │   ├── entrypoint.sh            # Volume ownership fix + gosu drop
│   │   ├── requirements.txt
│   │   ├── src/
│   │   │   ├── main.py
│   │   │   ├── stream.py
│   │   │   ├── detector.py
│   │   │   ├── events.py
│   │   │   ├── publisher.py
│   │   │   ├── cleanup.py           # Snapshot retention / daily pruning daemon
│   │   │   ├── camera_health.py     # Online/offline tracking + alerts
│   │   │   ├── evaluator.py         # Model evaluation runner (SSE)
│   │   │   ├── fair_lock.py         # FIFO inference lock (cross-camera fairness)
│   │   │   ├── metrics_store.py     # SQLite system_metrics writer
│   │   │   ├── model_pool.py        # Ref-counted YOLO model cache
│   │   │   ├── scheduler.py         # Arm/disarm (fixed-time + solar)
│   │   │   ├── snapshot_grabber.py  # On-demand RTSP snapshot over Redis req/resp
│   │   │   ├── stats_collector.py   # CPU/GPU/RAM/FPS collector
│   │   │   └── visit_tracker.py     # Detection → visit session grouping
│   │   └── tests/
│   ├── web/                         # FastAPI + Jinja web UI
│   │   ├── Dockerfile
│   │   ├── entrypoint.sh            # Volume ownership fix + gosu drop
│   │   ├── requirements.txt
│   │   ├── src/
│   │   │   ├── start.py             # Startup: launches uvicorn on 8080 (Caddy proxies in)
│   │   │   ├── main.py
│   │   │   ├── config_model.py      # Pydantic structured config schema
│   │   │   ├── config_store.py      # Atomic YAML load/save + stale-key stripping
│   │   │   ├── config_backup.py
│   │   │   ├── config_redact.py     # Viewer-role secret masking
│   │   │   ├── actuation_db.py      # Read-only deterrent.db access
│   │   │   ├── audit.py             # audit_events table + writer
│   │   │   ├── auth.py              # bcrypt + session + lockout + roles
│   │   │   ├── route_auth.py        # Login/logout/setup routes
│   │   │   ├── db.py
│   │   │   ├── routes/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── about.py
│   │   │   │   ├── actuations.py    # Deterrent actuation log + SSE
│   │   │   │   ├── admin.py         # Admin dashboard incl. logs tab
│   │   │   │   ├── audit_log.py     # /admin/audit-log viewer
│   │   │   │   ├── auth.py          # Auth-gated helpers
│   │   │   │   ├── config.py        # Structured + raw YAML config editor
│   │   │   │   ├── dashboard.py
│   │   │   │   ├── deterrent.py     # Device status, test-fire, defaults UI
│   │   │   │   ├── events.py
│   │   │   │   ├── feedback.py
│   │   │   │   ├── models.py
│   │   │   │   ├── snapshot.py      # Token-scoped snapshot serving
│   │   │   │   ├── stats.py         # System stats SSE
│   │   │   │   ├── training.py      # Training data dashboard + export
│   │   │   │   └── users.py         # User CRUD, API tokens
│   │   │   ├── static/
│   │   │   │   ├── config.js
│   │   │   │   └── style.css
│   │   │   └── templates/
│   │   │       ├── about.html
│   │   │       ├── actuations.html
│   │   │       ├── audit_log.html
│   │   │       ├── backups.html
│   │   │       ├── base.html
│   │   │       ├── config.html
│   │   │       ├── dashboard.html
│   │   │       ├── deterrent.html
│   │   │       ├── evaluate.html
│   │   │       ├── events.html
│   │   │       ├── feedback.html
│   │   │       ├── login.html
│   │   │       ├── logs.html
│   │   │       ├── models.html
│   │   │       ├── setup.html
│   │   │       ├── stats.html
│   │   │       ├── training.html
│   │   │       ├── users.html
│   │   │       ├── visits.html
│   │   │       └── partials/
│   │   │           ├── arm_badge.html
│   │   │           └── event_rows.html
│   │   └── tests/
│   ├── notifier/
│   │   ├── Dockerfile
│   │   ├── entrypoint.sh
│   │   ├── requirements.txt
│   │   ├── src/
│   │   │   ├── main.py
│   │   │   ├── discord.py
│   │   │   ├── email_notifier.py
│   │   │   ├── webhook.py
│   │   │   ├── ntfy.py
│   │   │   ├── notification_queue.py
│   │   │   ├── channel_dispatcher.py  # Per-channel bounded delivery queues (FDY-0572)
│   │   │   ├── snapshot_utils.py
│   │   │   ├── digest.py            # Daily/weekly/monthly summary formatter
│   │   │   ├── digest_db.py
│   │   │   └── digest_scheduler.py
│   │   └── tests/
│   ├── deterrent/                   # Physical deterrence via Tuya Cloud API
│   │   ├── Dockerfile
│   │   ├── entrypoint.sh
│   │   ├── requirements.txt
│   │   ├── src/
│   │   │   ├── main.py              # Redis subscriber + dispatcher
│   │   │   ├── cloud_controller.py  # tinytuya.Cloud wrapper
│   │   │   ├── randomizer.py        # Device selection / timing
│   │   │   ├── cooldown.py
│   │   │   ├── battery_monitor.py
│   │   │   ├── request_handler.py   # Redis req/resp for test-fire + status
│   │   │   ├── actuation_db.py      # SQLite writer for deterrent.db
│   │   │   └── actuation_models.py  # Pydantic actuation event schema
│   │   └── tests/
│   ├── caddy/                       # Reverse proxy (TLS termination)
│   │   └── Dockerfile               # Copies config/caddy-entrypoint.sh, caddy_config.py and shared/tls_safety.py
│   ├── log-streamer/                # Sidecar - tails Docker logs, publishes to Redis
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   ├── src/
│   │   │   └── main.py
│   │   └── tests/
│   └── training-controller/         # Allowlisted detector stop/restore API (training profile)
│       ├── Dockerfile
│       ├── requirements.txt
│       ├── src/
│       │   └── main.py
│       └── tests/
├── shared/                          # Code shared across service containers
│   ├── models.py                    # Pydantic event models
│   ├── config_watcher.py            # Mtime-based config hot-reload helper
│   └── atomic_ref.py                # Thread-safe swap for hot-reload targets
├── training/
│   └── train.py                     # Standalone YOLO fine-tuning CLI
├── infra/
│   ├── backfill-training-controller-token.sh # Upgrade credential migration
│   ├── orin-runner/
│   │   ├── Dockerfile
│   │   └── entrypoint.sh
│   ├── docker-compose.runner.yml
│   └── orin-setup.sh
└── .github/
    └── workflows/
        ├── ci.yml                   # Lint, type check, pytest (PR and main push)
        ├── build.yml                # Docker image builds (PR: full; main: cache only)
        ├── release.yml              # Build + push to GHCR on tag push
        └── cleanup.yml              # Retired; hosted-only skipped tombstone
```

## Container Base Images

- **detector (Jetson):** `dustynv/l4t-pytorch:r36.4.0` (CUDA, cuDNN, PyTorch, TensorRT). Compatible with L4T r36.4.7. GPU via NVIDIA Container Runtime (`docker-compose.gpu.yml` override).
- **detector (x86):** `pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime` (CUDA, cuDNN, PyTorch). Uses GPU when NVIDIA runtime available, falls back to CPU. Published as `scarguard-detector-x86`. The PyTorch tag is parameterized via `ARG PYTORCH_TAG` in `Dockerfile.x86`: override with `--build-arg PYTORCH_TAG=<tag>` to test a different version. Bump the default when cutting a release.
- **web, notifier, deterrent, off-watchdog, log-streamer, training-controller:** `python:3.11-slim`: no GPU needed.
- **caddy:** `caddy:2-alpine` + Python for config parsing.
- **redis:** `redis:7-alpine` (digest-pinned in `docker-compose.yml`).

### Non-root containers

The stateful application containers (detector, web, notifier, deterrent) create a `scarguard` system user and run the application as that user for defense in depth. Since `setup.sh` creates Docker volumes as root, each service has an `entrypoint.sh` that:

1. Starts as root
2. Fixes volume ownership (`chown -R scarguard:scarguard`) on first boot (sentinel file prevents slow re-chown on restarts with large snapshot volumes)
3. Drops to `scarguard` via `gosu` before executing the application

Each service uses a per-service sentinel file (`.ownership-fixed-{detector,web,notifier,deterrent}`) so services sharing the same volume don't skip each other's chown.

The `log-streamer` runs as a non-root user and reaches only the read endpoints
exposed by `docker-socket-proxy`. The training-controller runs as root inside its
minimal container so it can open the socket, but its API is detector-only.

The log streamer replaces its Docker SDK client after three streams end within
ten seconds. Re-attachments request 100 recent lines and suppress lines already
present in the Redis buffer. Each buffer entry couples its displayed text with
its container-and-timestamp identity so Redis eviction cannot split their state.
The rolling publication count remains available at
`scarguard:logs:published:5m:count` for diagnostics. The Compose healthcheck
reads the separate expiring `scarguard:logs:health` manager-status key, so a
quiet but attached sidecar remains healthy while an attachment failure or
quick-EOF loop does not.

CI bypasses the entrypoint with `--user root --entrypoint ""` for benchmark and test steps that need root write access.

## Named Volumes

All application data is stored in Docker named volumes (not bind mounts). This simplifies deployment and makes the project consumable without host-path dependencies.

| Volume | Service(s) | Access | Purpose |
|--------|-----------|--------|---------|
| `scarguard-config` | all application containers | rw (web, caddy-data), ro (detector, notifier, deterrent, off-watchdog) | `scarguard.yml` config + manual TLS certs (`certs/` subdirectory) |
| `scarguard-data` | detector, web, notifier, deterrent, off-watchdog, trainer | rw (detector, web, deterrent, trainer), ro (notifier, off-watchdog) | SQLite DBs, snapshots, training workspace, durable logs, the config decryption key, and the model candidate store (`/data/model_store`: candidates, rollback copies, `history.jsonl`) |
| `scarguard-models` | detector, web, notifier, trainer | rw (web: admin promotion/rollback only), ro (detector; notifier for digest storage size; trainer for base models) | Live YOLO model files (`.pt`, `.engine`, `.onnx`) |
| `scarguard-notifier` | notifier | rw | Notifier retry queue state |
| `scarguard-caddy-data` | caddy | rw | Caddy Let's Encrypt cert storage |
| `scarguard-redis-data` | redis | rw | Redis persistence |
| `training-controller-state` | training-controller | rw | Detector lease ownership and crash-recovery state |

Model candidates (FDY-0565): the trainer mounts `scarguard-models` read-only and publishes
weights to `/data/model_store/candidates`. Only the web service's admin promotion and
rollback routes write `/models`. Both services share `/data`, so the store's ledger and
manifests are no more trustworthy than the trainer container. Promotion re-hashes and
re-validates the candidate bytes regardless. Rollback copies are kept until removed by hand.

Docker access is mediated as follows (never mounted into web or trainer):

| Bind mount | Service | Purpose |
|------------|---------|---------|
| Docker socket via read-only proxy | log-streamer | Tails container logs and publishes to Redis |
| `/var/run/docker.sock:/var/run/docker.sock:ro` | training-controller (training profile only) | Narrow API stops/starts only the Compose detector service for exclusive training GPU access. The bind mode does not make Docker API writes read-only; the controller's allowlist is the boundary. |

> **Security note:** `web`, `trainer`, and `log-streamer` do not receive Docker
> write access. The opt-in training-controller is deliberately privileged but
> exposes only acquire/heartbeat/release/recover operations for the detector;
> it persists the exact container ID and never starts a detector it did not stop.

### Migrating from bind mounts (v0.7 and earlier)

Installations that used `DATA_DIR` bind mounts can migrate to named volumes using the one-time `migrate-to-volumes.sh` script (not tracked in git, generate or download it for the upgrade).

## Container Registry

All application images pushed to **GitHub Container Registry (ghcr.io)**. Orin pulls from GHCR for production.

## Hardware (Reference Setup)

ScarGuard works with any RTSP cameras and any Docker host with an NVIDIA GPU. The reference deployment uses:

- **Compute:** NVIDIA Jetson Orin Nano, JetPack 6.2.1 (L4T 36.4.7), hardwired into UniFi fabric
- **Cameras:** 2x UniFi cameras (G3 Flex + G5 Flex) streaming RTSP: any RTSP camera works
- **Deterrence (future):** Physical deterrence hardware (solenoid valves, relays) will be managed by companion project "Scar's Revenge," which receives webhook notifications from ScarGuard
- **Network:** Host and cameras on the same LAN with layer 2 connectivity to RTSP sources

> **Portability:** Two detector images: `scarguard-detector` (Jetson/L4T ARM64) and `scarguard-detector-x86` (x86 CUDA+CPU). Web, notifier, and caddy images are multi-arch. `setup.sh` auto-selects the correct detector image via `DETECTOR_IMAGE` env var.

## CI/CD Strategy

### Runners

scarguard is a **public** repo, so GitHub-hosted runners are free and
unlimited. Placement follows one question: what does the job actually need?

| Need | Destination | Jobs |
|---|---|---|
| The Orin's GPU | `[self-hosted, linux, arm64, jetson]` | `release-detector` (version-tag push only) |
| arm64, no GPU | `ubuntu-24.04-arm` | `build-trainer`, `release-trainer` |
| A Docker daemon | `ubuntu-latest` | all 10 x86 image build/release jobs, `compose-smoke-test` |
| Neither | `ubuntu-latest` | lint, typecheck, 5x pytest, `update-benchmarks`, `create-release` |

**Only the release detector job uses the Orin.** `release-detector` runs a
real GPU smoke test (`torch.cuda.is_available()`) and the inference benchmark
under the single-tenant GPU lease. The workflow trigger and job guard limit it
to a push of a `vMAJOR.MINOR.PATCH` tag. Pull requests, main pushes, schedules,
and workflow dispatches cannot schedule the production runner.

**The trainer does not.** It is an arm64 L4T image, but no step in either
trainer job touches the GPU: the import checks run without
`--runtime nvidia`, and `torch.version.cuda` is a string attribute, not a
device query. `release-trainer` is build-and-push only. Both therefore run
on GitHub's native arm64 runners, which also removes the
`orin-maintenance-approved` gate from `build-trainer`: that gate existed
only because the job ran on the controlled production host, and leaving it
would have silently skipped trainer validation on every PR.

**The compose smoke test is not a lab or Orin job.** It runs x86 in CPU
mode against `scarguard-detector-x86`. It needs a real Docker daemon, which
is exactly what a GitHub-hosted runner provides.

**Nothing in this repo uses the `lab` ARC pool.** The lab pool exists to
reach the lab (vCenter, the cluster, the lab CA, internal DNS). No scarguard
job needs any of that, so none belongs there. See the `github-ci` skill for
the full placement rule.

### Self-hosted runner scope

The retired x86 self-hosted runners were deregistered on 2026-09-08 and are
not selected by any ScarGuard workflow. `orin-nano` remains the sole
self-hosted runner because release validation requires its GPU. The standalone
cleanup workflow is retired: its ordinary PR trigger reaches only an
unconditionally skipped `ubuntu-latest` tombstone job. It has no schedule or
manual dispatch, no Docker prune, and no self-hosted selector. Release-only
cleanup is a separate future design.

This repository boundary does not replace GitHub administration. Restrict the
production runner to a dedicated runner group accessible only to the release
workflow, and expose production-capable secrets only through a protected
release environment. Those runner-group, environment, and secret restrictions
remain pending operational settings work and are not changed by repository
workflow edits.

The Orin runner uses the `infra/orin-runner/` Dockerfile. GPU builds and
benchmarks use the host Docker daemon.

### Orin GPU Lease (CI ↔ production coordination)

The Orin's 8GB unified memory holds exactly one GPU workload: the live detector, a training run, or a CI inference benchmark, the `orin-nano` runner is the same box as production. The release workflow's detector job therefore takes a lease via `.github/scripts/ci-gpu-lease.sh` before touching the GPU:

1. **Acquire:** atomically claim the trainer heartbeat key (`SET NX EX 600`): this waits out an active training run (up to 10 min, then fails with a re-run instruction) and blocks a new one from starting mid-benchmark; then pause the detector over the existing pause protocol (`shared/pause_protocol.py`) and wait for its ack.
2. **Release** (`if: always()`): drop the claim, resume the detector. Never fails the job.

Crash safety: the heartbeat key's TTL plus the detector's pause-timeout auto-resume guarantee a killed CI job cannot leave production paused. If the production stack (or detector) isn't running, acquire is a no-op. Redis access is via `docker exec` into the production redis container, so no Redis secret lives in CI.

There is no PR label override for this boundary. In particular,
`orin-maintenance-approved` cannot make a PR, main push, or dispatch eligible
for the production runner. Target validation outside a release is an explicit
operator maintenance procedure, not a repository CI workflow.

### Build & Deploy Flow

```
PR to main (ci.yml + build.yml - full validation)
  ├── GitHub-hosted ubuntu-latest (parallel):
  │   ├── Lint (ruff - all services)
  │   ├── Type check (mypy - web, notifier, deterrent)
  │   ├── pytest - web
  │   ├── pytest - notifier
  │   ├── pytest - deterrent
  │   └── pytest - training runtime (trainer + lifecycle controller,
  │       fake children/cgroups/Docker backend - never touches the Orin;
  │       installs services/trainer/requirements.txt on Python 3.11 while
  │       the trainer image runs Python 3.10, so trainer pins must install
  │       on both - e.g. numpy stays on a 3.10-capable release)
  │
  ├── GitHub-hosted ubuntu-latest (parallel):
  │   ├── Build web image (multi-arch) + amd64 test + Trivy
  │   ├── Build notifier image (multi-arch) + amd64 test + Trivy
  │   ├── Build deterrent image (multi-arch) + amd64 test + Trivy
  │   ├── Build log-streamer image + pytest + Trivy
  │   ├── Build training-controller image (multi-arch) + Trivy
  │   ├── Build caddy image (multi-arch)
  │   └── Build detector-x86 image + CPU benchmark + Trivy
  │
  ├── ubuntu-24.04-arm:
  │   └── Build trainer image (L4T arm64) + import smoke test
  │
  └── Compose smoke test (after all builds pass)

Merge to main (ci.yml - tests; build.yml - cache warming only)
  ├── ci.yml on ubuntu-latest: lint, type check, and every per-service
  │   pytest job re-run on main's own state (two green PRs can merge red)
  ├── build.yml on ubuntu-latest: Multi-arch builds only (warms GHA build cache)
  └── Trivy and compose smoke test are SKIPPED (passed on PR)

Tag push (release.yml)
  ├── Tag provenance gate, then Build workflow gate
  │   └── Python queries commit check-runs with GITHUB_TOKEN in its environment
  │       and job-level checks: read; failed or unfinished builds block release
  │
  ├── GitHub-hosted ubuntu-latest (parallel):
  │   ├── Build + push web to ghcr.io
  │   ├── Build + push notifier to ghcr.io
  │   ├── Build + push deterrent to ghcr.io
  │   ├── Build + push log-streamer to ghcr.io
  │   ├── Build + push training-controller to ghcr.io
  │   └── Build + push caddy to ghcr.io
  │
  ├── ubuntu-latest:
  │   └── Build + push detector-x86 to ghcr.io + CPU benchmark
  │
  ├── ubuntu-24.04-arm:
  │   └── Build + push trainer to ghcr.io
  │
  ├── Orin runner (GPU required):
  │   └── Build + push detector to ghcr.io + GPU benchmark
  │
  └── Post-release (ubuntu-latest):
      ├── Publish release-digests.json artifact
      ├── Append benchmarks to BENCHMARKS.md (auto-PR)
      ├── Create GitHub Release via sentania-labs/.github tag-to-release (attaches release-digests.json),
      │   then replace its notes with the image table, upgrade steps, and benchmarks
      └── Promote :latest tags

cleanup.yml
  └── Retired: PR-visible hosted-only skipped job; no schedule,
      dispatch, Docker prune, or Orin cleanup
```

### Runner Image Updates
Currently manual: SSH into Orin, rebuild runner image, restart container.

## Platform Selection (Environment Variables)

`setup.sh` auto-detects the platform and writes these to `.env`:

| Variable | Purpose | Jetson value | x86 + GPU value | x86 CPU-only value |
|----------|---------|-------------|-----------------|-------------------|
| `DETECTOR_IMAGE` | Detector container image | `ghcr.io/.../scarguard-detector` | `ghcr.io/.../scarguard-detector-x86` | `ghcr.io/.../scarguard-detector-x86` |
| `COMPOSE_FILE` | Compose files to load | `docker-compose.yml:docker-compose.gpu.yml` | `docker-compose.yml:docker-compose.gpu.yml` | `docker-compose.yml` |

The `docker-compose.gpu.yml` override adds `runtime: nvidia` and NVIDIA environment variables to the detector service. Without it, the detector runs on CPU.

## Host Prerequisites

Before running any containers, the Orin host needs:

1. Docker Engine installed
2. NVIDIA Container Toolkit installed and configured
3. `nvidia-container-runtime` set as default runtime
4. GitHub Actions runner container running (see `infra/` directory)

Use `infra/orin-setup.sh` for steps 1-3.

Test with:
```bash
docker run --rm --runtime=nvidia --gpus all dustynv/l4t-pytorch:r36.4.0 python3 -c "import torch; print(torch.cuda.is_available())"
```

## v1.14+ Additions

### Resource Limits

`docker-compose.yml` sets `mem_limit`, `cpus`, and `pids_limit` on
services as containment, not as a guarantee against host-global OOM.
Exception: the trainer expresses its CPU and pids limits under
`deploy.resources.limits` (and its memory limit lives in
`docker-compose.gpu.yml` the same way) so the base file and the GPU
overlay merge cleanly when stacked via `COMPOSE_FILE`. On the
Jetson's unified memory, the kernel may kill a training child while the trainer
container survives; admission control and persisted resource evidence handle
that case explicitly.
Defaults are sized for a Jetson Orin Nano:

| Service | mem | cpus | notes |
|---|---|---|---|
| detector | 3 GB | 4.0 | largest footprint, model + OpenCV + torch runtime |
| web | 512 MB | 1.0 | FastAPI + Jinja + CSP/HSTS middleware |
| notifier | 256 MB | 0.5 | read_only rootfs + tmpfs /tmp |
| deterrent | 256 MB | 0.5 | read_only rootfs + tmpfs /tmp |
| off-watchdog | 128 MB | 0.25 | independent OFF-only crash recovery; read_only rootfs |
| log-streamer | 128 MB | 0.25 | read_only rootfs + tmpfs /tmp |
| training-controller | 64 MB | 0.25 | detector-only Docker API boundary |
| trainer | 6 GB | 4.0 | limit includes child; unified-memory admission still applies |
| backup | 128 MB | 0.5 | periodic cycle, mostly idle |
| redis | 256 MB | 0.5 | + `--maxmemory 200mb --maxmemory-policy noeviction`, per-service ACL users |
| caddy | 128 MB | 0.5 | keeps NET_BIND_SERVICE for 80/443 |
| docker-socket-proxy | 64 MB | 0.25 | tecnativa proxy; exposes only CONTAINERS + EVENTS |

Override via a `docker-compose.override.yml` if you're on beefier hardware.

Every service also runs with `security_opt: no-new-privileges:true`
and `cap_drop: [ALL]` (Caddy re-adds only `NET_BIND_SERVICE`).

Redis uses `noeviction` (v1.16, FDY-0563): pause/rearm state, the trainer
heartbeat, rate-limit quotas and the signed OFF-watchdog leases (with their
deadline markers) can never be evicted. All stored data is bounded (TTLs,
`LTRIM`med log buffers), so the 200 MB cap is a safety limit; if it is ever
reached, writes fail and callers fail closed (activation denied, quota request
denied, lease write rejected) instead of state silently disappearing.

### Redis ACL users (v1.16, FDY-0563)

`config/redis-acl.conf` defines one least-privilege user per service;
`config/redis-entrypoint.sh` (bind-mounted read-only into the stock
`redis:7-alpine` image) turns it plus the `REDIS_PASSWORD_<SERVICE>` variables
into `/data/scarguard.acl` holding SHA-256 digests only, then starts
`redis-server --aclfile ... --maxmemory-policy noeviction`. Each container
gets `REDIS_USERNAME` and only its own credential; `REDIS_PASSWORD` (admin,
`default` user) is given to the redis container alone, for the healthcheck and
`docker exec redis redis-cli -a` operator sessions. `DETECTION_HMAC_KEY` is
delivered only to detector, notifier, deterrent, backup and web (redis,
log-streamer and config-api no longer receive it).

Upgrade: `sudo bash setup.sh` backfills the credentials (it calls
`scripts/migrate-redis-acl.sh .env`, which never prints a value) and recreates
the stack. Running `docker compose up -d` without the backfill starts Redis
with those service users disabled and names them in `docker compose logs
redis`; nothing falls back to the shared admin password. With an empty
`REDIS_PASSWORD` (CI smoke test) users are `nopass` but still ACL-limited.

Evidence limitations: Redis ACL semantics (selectors, `%R~` key patterns,
channel patterns) require Redis 7. The regression test
`services/web/tests/test_fdy_0563_regression.py` boots a disposable
redis-server through the real entrypoint and proves allowed/denied operations
per identity when a `redis-server` binary is on `PATH` (or named by
`SCARGUARD_REDIS_SERVER`); otherwise those cases skip and only the artifact,
entrypoint (with a stub server), migration-script and handler-level cases run.
The CI web test image has no redis-server, so the live cases are expected to
skip there; run them on a host with Redis 7 before release.

### Trusted Proxies

`web` runs behind Caddy inside the Docker network. By default, it trusts only
``127.0.0.1``. The reference `docker-compose.yml` configures a fixed subnet
for the default network (`172.24.0.0/16`) and explicitly passes it to `web` via
the ``SCARGUARD_TRUSTED_PROXIES`` environment variable so that Caddy's
``X-Forwarded-For`` headers are respected.  Override via the
``SCARGUARD_TRUSTED_PROXIES`` environment variable if your Docker install uses
non-default subnets or if you terminate TLS on an upstream proxy
beyond Caddy.

### Backup Architecture

The `backup` service runs SQLite's online-backup API against
`scarguard.db`, `auth.db`, and `deterrent.db` on a configurable
schedule (default 24h), writing gzipped output to
`/data/backups/{db}/{ISO-timestamp}.db.gz`. Retention is 14 daily +
8 weekly by default. Manual triggers via Redis or the admin UI at
`/admin/db-backups`. Full restore procedure lives in `BACKUP.md`.

The backup volume is the same `scarguard-data` Docker volume that
holds the source databases, so off-device replication is the
operator's responsibility, see the `BACKUP.md` guidance on rsync /
rclone / NAS copy.

### Secret Rotation Playbook

`/data/secret_key` (Fernet key used to encrypt sensitive YAML
fields, Tuya creds, SMTP passwords, webhook URLs, ntfy tokens):

1. `docker compose stop web notifier deterrent`
2. Back up the current config: copy `scarguard.yml` and
   `/data/secret_key` somewhere safe, you can't decrypt existing
   fields once the key is replaced.
3. Delete `/data/secret_key`. Start `web`; it will generate a new
   key on first boot.
4. Re-enter all encrypted fields via the admin UI (Tuya creds,
   channel secrets). Save each form.
5. Start `notifier` and `deterrent`.

A proper `scripts/rotate-secret-key.sh` that re-encrypts in place
is v1.15 work (tracked in ROADMAP.md).

`DETECTION_HMAC_KEY` (signs detection events on Redis),
`TRAINING_CONTROLLER_TOKEN` (authenticates the allowlisted detector lifecycle
API), `REDIS_PASSWORD` (admin) and the per-service `REDIS_PASSWORD_<SERVICE>`
credentials (delete the line and re-run `scripts/migrate-redis-acl.sh .env` to
rotate one):

1. Regenerate in `.env`: either re-run `setup.sh` (backfill path)
   or edit the values directly. See `.env.example` for generation
   one-liners.
2. `docker compose down && docker compose up -d`.

### Root CA in repo

`infra/orin-runner/sentania Lab Root 2.crt` is the public root
certificate for the Sentania Lab internal PKI. It's used by the
Orin-runner container to validate TLS to internal services. This
is the certificate *only*, not a private key. Intentional ship.

### v1.17.1 deterrent safety patch

The emergency-off ordering fix changes only the deterrent application. It adds
no infrastructure or configuration requirements. Local checks use the actual
controller and worker paths with a fake Tuya client and deterministic thread
barriers; they do not actuate the pond or measure physical device latency.

## v1.17.1 validation changes

`scripts/lint.sh` is the shared local/CI Ruff entry point, covering every
service's source and tests, plus shared/training code (Ruff 0.15.7). The web CI
job also installs Playwright 1.63.0 and Chromium and runs
`SCARGUARD_BROWSER_TESTS=1 pytest services/web/tests/test_events_browser.py`.
These tests start an isolated local web process with temporary SQLite/config
files and fixture sessions, without contacting cameras or Tuya. Locally,
`SCARGUARD_CHROME=/path/to/chrome` can select an installed browser.

Event review requires no migration, new service, environment variable or
volume. The existing Redis event stream signals filtered database refreshes;
refresh pauses during active review.
