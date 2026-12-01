# Relate CLI install verification

Record of how the optional Relate CLI was checked and installed for the MCP
path. The binary itself is **not** in this repository. Install location is
the official default, `$HOME/.local/bin/relate`. No sudo, no system paths,
no accounts, no API keys.

Checked on 2026-12-02 (KST). Official sources:

- Install guide: https://relatedb.ai/docs/get-started/install/
- Security / signing: https://relatedb.ai/docs/reference/security/ (verified against relate 1.5.0)
- Public key file: https://github.com/relatedb/relate/blob/main/distribution/release-signing-key.pub
- GitHub release: https://github.com/relatedb/relate/releases/tag/v1.5.0

## Official published signing key

The security page, the `distribution/release-signing-key.pub` file, and the
`SIGNING_KEY` line inside `install.sh` were the same bytes:

```
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIHgv/GHY5mtv/HopH/J/T7KrTT7eOVFEG2ueT4iRKwbK relate-release
```

`ssh-keygen -lf` on that key reported the official fingerprint
`SHA256:BfnIA0YD0h+ldihdq8V1k/xFY91lm8mRCuVS21+3kzA`.

## `install.sh` SHA-256

`install.sh` is not listed in the release `SHA256SUMS` (that manifest covers
the CLI binaries). It was still checked against an official published copy:

| Source | SHA-256 |
|---|---|
| https://relatedb.ai/install.sh | `ba976fde6f753e114acbd55b4c7eb734c49cd3b3fa949552d6b993a530db57de` |
| https://github.com/relatedb/relate/releases/download/v1.5.0/install.sh | `ba976fde6f753e114acbd55b4c7eb734c49cd3b3fa949552d6b993a530db57de` |

The two files were byte-identical (20333 bytes). The script was inspected
before it ran: `INSTALL_DIR` is `$HOME/.local/bin`, and it does not use sudo.

## Signed release manifest

The official manual checks from the security page were run on the v1.5.0
assets *before* `install.sh` was executed:

```
ssh-keygen -Y verify -f allowed_signers -I relate-release -n relate-release -s SHA256SUMS.sig < SHA256SUMS
```

Result: `Good "relate-release" signature for relate-release with ED25519 key SHA256:BfnIA0YD0h+ldihdq8V1k/xFY91lm8mRCuVS21+3kzA`.

`SHA256SUMS` first line: `# relate-release-version: v1.5.0`.

Published checksum for this platform's CLI: `fc4eec69a6bd1d6ece7a08fb058171d932aeee0ab4c53b6b8be194263a59dd1c  relate-linux-amd64`.

`https://relatedb.ai/releases.json` listed `latest.tag` as `v1.5.0`, matching
the `relate-db==1.5.0` Python client already pinned in this repo.

## Install

The already-hashed local copy of `install.sh` was run (not a live
`curl | bash` pipe). The script itself repeated the signature and checksum
checks, printed `relate-linux-amd64: OK`, and installed Relate v1.5.0 to
`$HOME/.local/bin/relate`. The installed file's SHA-256 matched the signed
`relate-linux-amd64` line.

Anonymous CLI telemetry was then turned off with `relate telemetry off`
(local config only).
