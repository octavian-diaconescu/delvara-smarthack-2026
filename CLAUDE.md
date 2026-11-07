# Delvara: working rules

These rules apply to everyone working in this repo, people and agents. Plans live in `docs/plans/`; `00-contract.md` is the source of truth for shared interfaces.

## Git rules

### Branches and PRs
- Never work directly on `main`. Every change goes through a PR, with CI passing.
- One task, one branch, one PR. Use the branch name from the track's plan (`engine/parser`, `product/history`, and so on).
- The senior reviews and merges every engine PR. Merge with **squash** only.
- Branch protection is not available on this private repo, so nothing blocks a direct push or a merge commit. Follow these rules anyway.

### Agents
- Commit or push only when a human asks.
- Do not open a PR until a human says to, even if the branch is already pushed.
- Do not add `Co-Authored-By` lines to commits or "Generated with Claude Code" lines to PR descriptions.

### Protected files
- `backend/delvara/models.py`, `backend/delvara/catalog.py`, `backend/pyproject.toml`, `backend/uv.lock` and `backend/Dockerfile` are frozen. Change them only through a `contract/*` PR opened by the senior, with all three humans pinged. Dependency additions go through `contract/deps-*`.
- `tests/fixtures/validation/public_validation_set/` is read-only. Do not move or rename anything in it.
- Tracks do not edit `README.md`. Put what you would document in the PR description.

### Secrets
- Never commit a real key. `.env` is git-ignored, and CI runs gitleaks on every PR.
- Enable the secret-scan hook once per clone:

  ```bash
  git config core.hooksPath .githooks
  ```

### Freeze and tags
- Tag `rc` on Sun 07:30. After that, an engine change needs a failing harness test that proves the bug.
- Tag `final` at upload time, by 10:00 on Sunday at the latest. Nothing after that tag counts, and no code changes follow it.
