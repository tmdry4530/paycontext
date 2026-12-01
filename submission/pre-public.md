# Pre-public checklist (local notes)

These are notes for a later public release. Nothing in this tree is
published, pushed, or submitted. The user has to do the public steps.

## GitHub topic `relate`

The official submission checklist asks the **public** GitHub repository
to include the topic `relate`.

This is a **user action** in repository settings, not something an agent
can do from this local-only tree (there is no remote):

1. After the user creates and publishes the repository, open the repo
   page on GitHub.
2. Click the gear icon next to **About**, or go to
   **Settings → General → Topics** (the Topics field on the repo
   settings / About panel).
3. Add the topic `relate` (lowercase) and save.

Do not add the topic until the user has decided to make the repository
public. This file only records *where* to add it.

## License

The repository already includes an MIT `LICENSE` ("Copyright (c) 2026
PayContext authors") and the README points at it. **The user should
confirm MIT is the intended license before any public release.** Do not
treat this note as that confirmation.

Relate itself is Apache-2.0 and is used as a dependency, not vendored
here.

## Secret scan (gitleaks)

A free official gitleaks binary (v8.30.1, linux_x64) was downloaded to a
temporary directory, not into this repository. The archive SHA-256
`551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb`
matched the official `gitleaks_8.30.1_checksums.txt` from the
[v8.30.1 GitHub release](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1)
(checksums file SHA-256
`061476c21adaf5441516f96f185c1a4706a83cd6329b9b38762271b3d4a52fae`).

`gitleaks detect` was run over the **full git history**. After ignoring
one documented false positive (see `.gitleaksignore`), the result is
**0 leaks**.

The ignored finding is the official, published Relate release-signing
key fingerprint (`SHA256:…` on the Relate security page and in
`docs/mcp/install-verification.md`). It is not a credential or API key.
The `.gitleaksignore` entry pins that historical fingerprint so a full
history scan stays clean without rewriting commits.

Re-run on `main` after any later commit and before a public push.

## Absolute machine paths

Tracked files were scanned for absolute machine-specific prefixes
(workspace roots and home directories). None were found. Portable
shebangs (`#!/usr/bin/env python3`) and documented conventions such as
`$HOME/.local/bin` are intentional and are not machine-specific paths.

## Contest-period range (snapshot)

First commit: `4ed3b5b4935f092b268838a59d649f65bcc4542b`
(2026-12-02 01:27 KST / 2026-12-01 08:27 PST).

Through: **HEAD of `main`** at the time the public repository is
published. Refresh that tip before submission. The Devpost draft in
`submission/devpost-en.md` uses the same range wording.

## Demo video

The local recording lives at `docs/demo/paycontext-demo.mp4` and is
gitignored. Uploading it to YouTube or Devpost is a **user action** and
is not done here.
