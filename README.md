# evilginx2 — patched fork

Fork of [kgretzky/evilginx2](https://github.com/kgretzky/evilginx2) with built-in fingerprints neutralized and a CI/CD pipeline that auto-patches and releases on every upstream version.

> For authorized red team engagements only.

---

## What this fork does

evilginx2 ships two static calling cards that allow detection regardless of configuration:

| Fingerprint | Location | Original value |
|---|---|---|
| `X-Evilginx` HTTP header | `core/http_proxy.go` — injected into every proxied request via an obfuscated `strings.Replace` | `X-Evilginx` |
| TLS Root CA strings | `core/certdb.go` — baked into every self-signed cert the tool generates | `Evilginx Signature Trust Co.` / `Evilginx Super-Evil Root CA` |

This fork patches both on every build via `patch_evilginx.py`.

---

## Pre-built binaries

Each release on this fork corresponds to an upstream release, automatically synced, patched, and compiled for 5 platforms:

| Platform | File |
|---|---|
| Linux amd64 | `evilginx2-vX.Y.Z-linux-amd64` |
| Linux arm64 | `evilginx2-vX.Y.Z-linux-arm64` |
| macOS amd64 | `evilginx2-vX.Y.Z-darwin-amd64` |
| macOS arm64 | `evilginx2-vX.Y.Z-darwin-arm64` |
| Windows amd64 | `evilginx2-vX.Y.Z-windows-amd64.exe` |

Each binary ships with a `.sha256` checksum file.

---

## patch_evilginx.py

Standalone patcher — works on any local evilginx2 checkout.

```bash
# polymorphic (default) — random convincing-looking values on every run
python3 patch_evilginx.py

# reproducible poly run
python3 patch_evilginx.py --mode poly --seed 1337

# remove entirely — empty header, neutral cert strings
python3 patch_evilginx.py --mode remove

# custom values of your choice
python3 patch_evilginx.py --mode custom \
    --header "X-Request-Id" \
    --org "DigiCert Inc" \
    --cn "DigiCert Global Root CA"

# dry-run — print result without writing files
python3 patch_evilginx.py --mode poly --dry-run

# point at a different repo (default: directory of the script)
python3 /path/to/patch_evilginx.py --repo /path/to/your/evilginx2
```

After patching, rebuild normally:

```bash
go build -trimpath -ldflags="-s -w" -o evilginx2 .
```

### Patch modes

Both fingerprints are always patched together.

| Mode | `X-Evilginx` header replacement | TLS cert replacement |
|---|---|---|
| `poly` (default) | Random realistic-looking header name (e.g. `X-Edge-Context`) | Random real CA identity (e.g. `DigiCert Inc` / `DigiCert Global Root CA`) |
| `remove` | Removed entirely — `getHomeDir()` returns `""`, both call sites stripped | `Certificate Authority` / `Root CA` |
| `custom` | Your value via `--header` | Your values via `--org` / `--cn` |

---

## CI/CD pipeline

`.github/workflows/sync-and-release.yml` runs every 6 hours:

1. **Check** — compares latest upstream tag vs latest fork release tag
2. **Build** — if new upstream release detected: sync code, apply patch, compile 5 platforms (CGO disabled, `-trimpath -ldflags="-s -w"`)
3. **Release** — publish GitHub release with all binaries + checksums

Manual trigger available via Actions → `sync-patch-release` → Run workflow, with optional inputs:

| Input | Default | Description |
|---|---|---|
| `patch_mode` | `poly` | `poly`, `remove`, or `custom` |
| `custom_header` | — | Header name for `custom` mode |
| `custom_org` | — | TLS cert Organization for `custom` mode |
| `custom_cn` | — | TLS cert Root CA CN for `custom` mode |
| `force_rebuild` | `false` | Rebuild even if already at upstream version |

---

## Upstream README

See [README.upstream.md](README.upstream.md) for the original evilginx2 documentation (usage, phishlets, configuration, etc.).
