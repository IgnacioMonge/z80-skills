# Project Progress

## Host Setup

[Grok and Claude](../README.md#installation) share `skills/`. Grok uses
`[skills].paths`. Pass `-SkipClaudeCleanup` to the [Grok installer](../scripts/install-for-grok.ps1)
to preserve Claude's junctions or symlinks during cleanup of obsolete copies.

## Publication Gate

Before publishing, run the applicable [checks](latest_session_work.md) and
validate all skills and manifests. Each push needs a committed [changelog](../CHANGELOG.md)
covering all changes since the last stable release, or the full history for
the first release. A push alone needs no version bump.

On release, apply the [version policy](../AGENTS.md#release-versioning) to
all three manifests and derive release notes from the changelog.
