# Git history cleanup

Use this when a file or note that must stay local was committed, and a normal new commit is not enough because older commits still contain it.

This repo already went through that cleanup. Local config files stay on disk and are ignored. They are not part of git history on `main`.

## What happened here

1. The first backend commit included a local config example file and README setup notes.
2. A later commit removed those from the current tree, but `git log` / `git show` on the first commit still exposed them.
3. History was rewritten so every commit on `main` is free of those files and notes.
4. Application code was left intact. Runtime still reads local machine config; that file is not committed.

## Steps followed

1. Stopped. Did not keep pushing the leaked history.
2. Confirmed GitHub still had the original commits, so a clean clone was available as a backup.
3. Cloned GitHub into a temp folder. Did not rewrite the working copy first.
4. Installed `git-filter-repo`.
5. Rewrote the clone with `--file-info-callback`, not a repo-wide `--replace-text` pass.
   - Dropped the example config file from every commit.
   - Edited only `README.md` and `.gitignore`.
   - Left `app/`, `tests/`, and other code files unchanged.
6. Verified the rewritten clone:
   - `git log --all --full-history -- .env.example` is empty
   - `git grep` on `main` finds no example/local config filenames
   - `app/core/config.py` still loads local settings
   - tracked file count is unchanged except for the removed example file
7. Pointed the local `main` branch at the rewritten history.
8. Left GitHub unchanged until a force-push of `main` is explicitly approved.

## If you get stuck in this situation

1. **Do not push again.** Another normal push does not erase old commits.
2. **Do not use `git commit --amend` after the bad commit is already on GitHub.** Amend does not remove the old object from the remote.
3. **Keep a backup.** Clone the remote, or create a branch/tag before rewriting. A rewrite expires reflogs.
4. **Rewrite a fresh clone, not a dirty working tree.** Uncommitted local files are easy to lose or mix in.
5. **Remove the file from every commit.** Use `git filter-repo --path <file> --invert-paths`, or a `--file-info-callback` that returns `None` for that filename.
6. **Do not run repo-wide `--replace-text` with short strings.** `--replace-text` matches substrings in every file. A short token can rewrite application code. The default replacement is the literal text `***REMOVED***` when a line has no `==>newvalue`.
7. **If you must edit docs in history, limit the callback to those filenames.** Never let a replacement touch `.py`, `.ts`, or lockfiles unless that is the actual leak.
8. **Verify before moving `main`.** Check:
   - the sensitive path is gone from `git rev-list --all`
   - app source still has the original settings/load logic
   - README/docs no longer describe the local file
   - `git status` does not start tracking the local file
9. **Keep the local file on disk.** Ignoring it is correct. Deleting the developer's only copy is not required for git cleanup.
10. **Publishing rewritten `main` needs a force push.** That rewrites GitHub history. Do it only after an explicit request. Warn first: anyone else with a clone must re-clone or reset to the new `main`.
11. **If real credentials were committed, rotate them.** History cleanup does not make an already-copied secret safe.
12. **If a rewrite corrupts files, restore from the untouched GitHub clone and rewrite again.** Do not try to patch a half-rewritten repo.

## Commands that worked

```powershell
python -m pip install git-filter-repo
git clone <repo-url> rewrite-clone
cd rewrite-clone
python -m git_filter_repo --file-info-callback path\to\callback-body.py
```

The callback body must be the inside of `file_info_callback`, not a full `def` wrapper. Return `(None, mode, blob_id)` to drop a file. Return `(filename, mode, blob_id)` to keep it.

After verification:

```powershell
git fetch <path-to-rewrite-clone> main
git checkout -B main FETCH_HEAD
```

Force-push only after explicit approval:

```powershell
git push --force-with-lease origin main
```
