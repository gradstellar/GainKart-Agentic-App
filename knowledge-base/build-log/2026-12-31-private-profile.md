# 2026-12-31: private profile folder

- Real details now go in `data/profiles/me/` (git-ignored); `skills/me/` holds public samples only
  (`decisions/0005`, P1-11).
- `make profile` copies the samples there and keeps any file you already have.
- Tests cover the sample fallback, the private override, no overwrite, and that git ignores the folder.
