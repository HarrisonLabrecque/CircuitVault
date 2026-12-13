# Development and Release Policy

The existing v0.1.0 release is historical. Starting with v0.2.0, completed development versions receive Git tags but no GitHub Releases or distributed executable releases until v1.0.0.

## Milestone procedure
1. Complete implementation and automated tests.
2. Verify GUI, migrations on backup copies and relevant integration behavior.
3. Update documentation and commit changes.
4. Check `git status` and `git log -1` to verify the intended commit.
5. Create an annotated tag, for example:

```bash
git tag -a v0.2.0 -m "CircuitVault v0.2.0 development milestone"
git tag --list
```

Tags are local unless pushed. On a public repository, pushed tags and commits can be visible and source archives may be available even without a GitHub Release. Keep tags local if they must remain unpublished. Do not overwrite existing tags without reviewing their history.

## v1.0.0 release gate
Complete end-to-end tests, real database migration checks, documentation review, Windows executable build and smoke test, then create the v1.0.0 tag and public release.
