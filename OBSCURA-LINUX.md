# Optional Obscura static renderer (experimental, Linux x86_64)

This optional local CLI uses an independently operator-installed **standard, non-stealth Obscura 0.2.9** binary inside a disposable sandbox. No external website is visited; it renders explicitly authorized, complete local public HTML or synthetic fixtures as an inline data document. No network access, arbitrary browser URL or action, JavaScript evaluation, login, proxy, private-network override, or external publishing. The default ClientRadar workflow remains the offline snapshot adapter.

Prerequisites: Linux x86_64 as a non-root user; working unprivileged user/network namespaces, bubblewrap, prlimit and system Python at the pinned system paths. Some containers disable namespaces. The CLI refuses rather than falling back. Windows/macOS and arbitrary container environments are not supported by this experimental path.

Acquire only the standard Linux x86_64 archive from the [official pinned v0.2.9 release](https://github.com/h4ckf0r0day/obscura/releases/tag/v0.2.9), independently confirm provenance and SHA256SUMS before extraction, and retain external license notices (Apache-2.0). The CLI does not download, install or bundle executables. Official archive SHA256: `c96b3997f6a9993b113d3f680d4c0799583dace51bc6329803b34d9ec9c71b25`. Underlying source commit `96b49561f5682443c560bd602829360d81b7b25f` has GitHub verified commit signature; release tag unsigned and separate build attestation not verified. This is not a reproducible-build claim. The CLI checks both exact executable sizes and SHA256 hashes before staging them in a new private directory.

Use the JSON snapshot described in [OBSCURA.md](OBSCURA.md), permission flag and exact local binary directory:

```sh
python -m clientradar.obscura_linux --snapshot ./authorized-snapshot.json --binary-dir ./verified-obscura-bin --confirm-source-permitted
```

The input must be fresh, complete and previously auditable, plain passive HTML in the supported tag/attribute subset. Embedded styles, images, links, scripts, forms, frames, external resources, event handlers, arbitrary declarations and comments are intentionally rejected. General browser compatibility is not promised. The browser runs with cleared environment, private ephemeral HOME and filesystem, non-root UID/GID, no capabilities, no new privileges, isolated network namespace, no external interface or IPv4 route, CPU/wall-time/file limits, and fixed browser arguments. No user workspace or home mounted. Read-only operating-system runtime paths remain visible; use a separately hardened disposable machine/container for adversarial workloads. Do not run on a machine with sensitive information stored in these runtime paths.

Screenshot bytes stay inside disposable tmpfs; only small validated PNG dimensions, byte count and SHA256 are returned. No source text, screenshot, credentials or customer records are persisted or sent. This remains unverified local research metadata: no website ownership/absence, qualification, accuracy or live-network claim. Any failure aborts without fallback.

This feature is not a production live browser. Public URL rendering would require independent policy-mediated egress, DNS pinning, redirect/subresource checks, source permission, dependency provenance and stronger process/memory isolation tests. Never enable broad network access or bypass platform protections.

## Synthetic validation

On Linux x86_64, five isolated unit tests passed: passive input/permission gates, exact fixed non-shell command, pinned binary copy/refusal, stubbed success/failure and metadata validation. Actual v0.2.9 standard renderer runs through both the project function and CLI entry point passed on one controlled inline HTML fixture, independently generating the same 1280×720 PNG (11,458 bytes, SHA256 `6107abdb740fcc0a045c4e2f5407d5e8124fc623a18b1dee42204f72db45e2bb`). No external web request or customer record was used. The dependency binary and screenshot are not included in this patch.
