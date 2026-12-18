# CircuitVault — Development and Release Policy

**Document baseline:** v0.5.0 | **Updated:** 2026-12-18

## Standing policy

The existing v0.1.0 GitHub Release is historical. Starting with v0.2.0, completed development versions receive Git tags but no additional GitHub Releases or distributed executable releases until v1.0.0. Building locally for tests is permitted. Pushing a tag is not the same as creating a GitHub Release; pushed source and tags may still be visible if the repository is public.

## Document maintenance standard

These documents are cumulative, not separate files per version.

1. Keep standard filenames and repository-relative paths.
2. Append a new second-level heading using the exact semver: `## v0.5.0`, then its scope, additions/changes, constraints and evidence as appropriate.
3. Keep prior headings and requirement IDs; amend old requirements by reference in the new section rather than silently rewriting history.
4. Update the current-version label, README setup, schema target and roadmap status when they change.
5. In SRS, append new acceptance criteria with unique IDs; in SDD, record architecture/migration deltas; in USER_GUIDE, add new workflows; in TEST_PLAN, append new regression cases; in CHANGELOG, append the version's changes and verification status.
6. Document implemented vs proposed features and observed vs pending test results. Do not report all tests passing until the results are recorded.
7. Preserve the existing LICENSE unless an explicitly authorized licensing decision requires a change.

## Milestone procedure

- Complete scope, regression and relevant hardware testing. Review actual database migrations on backup copies.
- Review unresolved limitations and decisions; decide whether to defer any checks explicitly.
- Update documents and commit source/tests/docs together (or in traceable separate commits).
- Verify the intended commit and working tree; merge the development branch into main as appropriate.
- Add an annotated version tag only after acceptance. Inspect target before pushing; never overwrite an existing tag casually.
- Do not create a GitHub Release for pre-1.0 milestones.

## v0.1.0

Initial public release already published. Preserve its historical tag and release.

## v0.2.0

Inventory milestone gate: stock atomicity, CSV behaviors, valuation/filtering, existing functionality and schema 2 migration. Automated tests reported passed. Internal developmental tag only.

## v0.3.0

Discovery milestone gate: automated regressions, authorized hardware discovery, registration/history, cancellation and shutdown. Review migration on a backup and document outstanding limitations. Development tag only.

## v0.3.1

Corrective patch gate: Wi-Fi interface, resolution and permission troubleshooting; dialogue resize; prior USB and TCP behavior; full regression. Detection of every unadvertised device is not an acceptance guarantee. Development tag only.

## v0.4.0

### Milestone gate

Before tagging: verify live sensor pipeline, real serial/TCP publisher, validation, timestamps, session persistence, cancellation/shutdown, UI navigation and plots, export and schema 4 migration from a backup copy. Preserve older regressions. Record exact pass/fail evidence and any accepted deferral. See [TEST_PLAN.md](TEST_PLAN.md#v040).

### Suggested Git workflow

From the repository root after reviewing actual changes:

```bash
git status
git add README.md CHANGELOG.md docs/
git commit -m "docs: restructure cumulative documentation through v0.4.0"
git push origin version-0.4
```

Use the actual active development branch name if different. If already committed, do not manufacture another commit. After merging approved implementation and documentation into main, inspect the intended commit:

```bash
git switch main
git pull --ff-only origin main
git status
git log -1 --oneline
git tag -l v0.4.0
```

If the tag does not exist and the current main commit is the accepted version:

```bash
git tag -a v0.4.0 -m "CircuitVault v0.4.0 - Live sensor integration"
git show v0.4.0
git push origin v0.4.0
```

If it already exists, inspect it using `git show v0.4.0` and compare the commit to the intended milestone. Do not recreate, force-push or delete it without deliberate history review. If the repository is public, pushing the branch/tag can expose source archives even without a Release. Keep it local if confidentiality is necessary.

The documentation package does not execute Git commands or create any tags/releases.

## v0.5.0

**Development build.** Review the v0.5 test plan, backup and schema upgrade, real target hardware, package behavior and privacy of exports. Record deferred checks explicitly. Review changes on version-0.5 and merge the accepted commit before tagging. Check for an existing tag before running the following commands on the verified commit.

```bash
git tag -a v0.5.0 -m "CircuitVault v0.5.0 - Hardware monitoring"
git push origin v0.5.0
```

The ZIP creates no tag. Publication remains deferred until v1.0.0.

## v1.0.0

Final public release gate (future): confirm supported scope; complete end-to-end and migration acceptance; verify security assumptions, dependencies and license notices; test Windows packaging and persistent database locations; finalize documents and release notes; create v1.0.0 tag and GitHub Release.
