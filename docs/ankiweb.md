# Publishing to AnkiWeb & GitHub Actions

## What the automation is

`ankiweb-api` is a third-party, **unofficial** client for AnkiWeb's `/svc/*`
endpoints. Its GitHub Action logs in with your AnkiWeb credentials, uploads the
`.ankiaddon` to your listing, and can change the title, description, tags,
support page and supported Anki version ranges in the same request.

- Action: [`athulkrishna2015/ankiweb-api@v1`](https://github.com/athulkrishna2015/ankiweb-api)
  (the Node engine is the same as upstream `danny900714/upload-anki-addon@v1`).
- Because it uses a reverse-engineered API, AnkiWeb can change it at any time.
  Rehearse with `dry_run` before a real release and keep a manual upload path
  available.
- The action logs in with your **account email + password** (a single AnkiWeb
  session cookie). There is no separate API key. Never put credentials in the
  repository — use GitHub Secrets.

## Before you start

- Keep `README.md` under **65 535 bytes** — AnkiWeb rejects larger
  descriptions. CI and the release workflow both check this.
- Make sure `addon/manifest.json` matches the listing name/version.
- Run `python3 -m unittest discover -s tests` and smoke-test the built package.
- Decide on the supported Anki range, e.g. `2.1.1-26.05+`. Notation is
  `<start>-<end>` with optional `+` meaning "and all later versions". Each
  branch line needs a matching `.ankiaddon` line in `addon-files`.

## Setting the GitHub Secrets and variable

In the repo root, using the authenticated `gh` CLI (interactive prompts keep
the password out of shell history and process arguments):

```bash
gh secret set ANKIWEB_USERNAME      # your AnkiWeb login email
gh secret set ANKIWEB_PASSWORD      # your AnkiWeb password
gh variable set ANKIWEB_ADDON_ID --body "1234567890"   # only AFTER first publish
```

Or in the browser: **Settings → Secrets and variables → Actions**:

| Kind | Name | Value |
|------|------|-------|
| Secret | `ANKIWEB_USERNAME` | your AnkiWeb account email |
| Secret | `ANKIWEB_PASSWORD` | your AnkiWeb password |
| Variable | `ANKIWEB_ADDON_ID` | numeric AnkiWeb download code (set after the first publish) |

Notes:

- Secrets are masked in logs; variables are not — the add-on ID is public
  anyway, so a variable is appropriate.
- The built-in `GITHUB_TOKEN` needs `contents: write` (already set in the
  workflow) so the release job can attach the package with `gh release upload`.
- If your account requires 2FA or a verification challenge, do a manual login
  once, then retry the workflow. Do not store a session cookie as a secret.

## First publish (create the listing)

Leave `ANKIWEB_ADDON_ID` **unset**. With an empty `addon-id`, the action creates
a new AnkiWeb listing. The final step of the job prints the new ID:

```
Published AnkiWeb add-on ID = 1234567890
```

Copy that number into the repository variable and into `scaffold.py --id`
placeholders/docs if you still have them:

```bash
gh variable set ANKIWEB_ADDON_ID --body "1234567890"
```

Every later release will then **update** that listing instead of creating a
new one.

## Workflows

| File | Trigger | What it does |
|------|---------|--------------|
| `.github/workflows/ci.yml` | push to `main`/`master`, PR, manual | unit tests, syntax check, build-shape check, README size check |
| `.github/workflows/release.yml` | published GitHub release, manual | validate ref → tests → rebuild from tag → attach → upload to AnkiWeb |

### Draft → publish gate (recommended)

A tag alone does **not** publish. Create a draft release, inspect it, then
publish — that is the only gate before an irreversible AnkiWeb upload:

```bash
python3 -m unittest discover -s tests
python3 bump.py patch
# update changelog.md
git add . && git commit -m "Release v0.1.1"
git tag -a v0.1.1 -m "QScroller Touch Scroll v0.1.1"
git push origin main --tags
gh release create v0.1.1 --title "QScroller Touch Scroll v0.1.1" --notes "..." --draft
gh release edit v0.1.1 --draft=false   # fires the workflow
```

CI derives `0.1.1` from the tag, forces that version into `manifest.json`,
builds the package, attaches it to the release and uploads it to AnkiWeb. Do
not attach an asset yourself. The `tags` input is **space-separated** (`anki
productivity`), not comma-separated.

### Rehearse / re-run

**Actions → Release → Run workflow** with a `tag` input:

| `tag` | `dry_run` | Result |
|-------|-----------|--------|
| existing release tag (e.g. `v0.1.1`) | off | rebuild, re-attach, re-upload |
| existing release tag | on | tests + build only; nothing published |
| branch (e.g. `main`) | on | rehearsal from the branch; tree version used |
| branch | off | refused — nothing is published off an untagged commit |

### Manual upload fallback

1. `python3 make_ankiaddon.py 1.0.0`.
2. <https://ankiweb.net/shared/upload> → **Update an existing add-on**.
3. Title `QScroller Touch Scroll`, tags, support page = your GitHub URL, description =
   `README.md`, branch range e.g. `2.1.1-26.05+`.
4. Attach the `.ankiaddon` and submit. New listings may be reviewed first.

Users update via **Tools → Add-ons → Check for Updates**.

## Troubleshooting the action

| Failure | Fix |
|---------|-----|
| `Invalid credentials` / `Session expired` | Re-set `ANKIWEB_PASSWORD`; complete any browser verification |
| `Add-on not found` | `ANKIWEB_ADDON_ID` is wrong or unset — clear it for a first publish, set it afterwards |
| `Description too large` | Shorten `README.md` below 65 535 bytes |
| `Number of addon-files must match branches` | One `.ankiaddon` line per `branches` line |
| Upload succeeded but AnkiWeb shows old file | New listings are reviewed; wait or use the manual page |
| Action version breaks after an AnkiWeb change | Try the upstream `danny900714/upload-anki-addon@v1`, or upload manually |

## Pre-flight checklist

- [ ] Secrets/variable set in the repository, not in files.
- [ ] `dry_run` rehearsal passed.
- [ ] Version agrees across `VERSION`, `manifest.json`, changelog and tag.
- [ ] README < 65 535 bytes; branch range still valid.
- [ ] Tests pass; no `meta.json`, secrets or logs in the ZIP.
- [ ] Package installs cleanly from file in a fresh profile.
- [ ] Support tab / post-update welcome behaves (opt-out persists).
