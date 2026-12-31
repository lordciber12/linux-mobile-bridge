# Security policy

Back to the [README](README.md). / Política de seguridad.

## Reporting a vulnerability / Reportar una vulnerabilidad

Please report security problems **privately**, not in a public issue.

EN: on this repository's GitHub page open the **Security** tab and choose **Report a vulnerability** (GitHub Security Advisories). Include the affected version, steps to reproduce and the impact.
ES: en la página del repositorio abre la pestaña **Security** y elige **Report a vulnerability** (GitHub Security Advisories). Incluye la versión afectada, los pasos para reproducirlo y el impacto.

If that option is not visible to you, open a public issue that says only that you have a security report, without technical details, and the maintainer will arrange a private channel.

## Scope

In scope: ways to make `lmb` run a command outside its allowlist, bypass the typed confirmation, write outside the intended local paths, leak unredacted identifiers, or reach the local GUI server from another origin or host.

Out of scope: vulnerabilities in ADB, libimobiledevice or other tools it wraps (report them upstream), and attacks needing a compromised computer.

## Status

This is an early alpha tested only with fake binaries. It has had no independent security audit. Supported version: the latest commit on the default branch.
