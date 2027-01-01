---
name: update-dependencies
description: Update the packages and tools this site is built with, beyond what Dependabot does by itself. Use it to review a Dependabot pull request, upgrade Decap CMS (/admin) or decap-server, do a big (major) version jump, fix a Dependabot security alert, clean up `overrides` in package.json, or answer "are our dependencies up to date?". Also for the issue "Decap CMS needs an update".
---

# Update dependencies

Dependabot opens small updates every week (`.github/dependabot.yml`). This skill is for the rest. `docs/developer-guide.md`, section "Updating packages", explains the whole setup.

## Rules

- Work on a new branch from an up-to-date `main`. One subject per pull request: never mix a major version, a Decap upgrade and routine updates.
- Don't commit, push or merge until the user says so. A merge publishes the live site.
- Never go below the version on `main` without saying why.
- Use a version that is at least 3 days old (`npm view <package> time --json`), unless it fixes a security problem.
- Read the release notes between the two versions before a major or Decap upgrade. Look for what this site uses.
- Don't silence a failing test to get an update in. Find out what changed.
- Say what you tested and what you didn't.

## 1. See what is out of date

```bash
gh pr list --author "app/dependabot"
gh api "repos/greek-house-rotterdam/ghrweb/dependabot/alerts?state=open" --jq '.[] | [.number, .dependency.package.name, .security_advisory.severity] | @tsv'
npm outdated
uv lock --upgrade --dry-run
uv run python3 .github/scripts/check_decap.py
```

`npm outdated` also ends with an error code when it only found newer versions. Then do the parts below that apply.

## 2. A Dependabot pull request

1. Read the list of packages and the release notes in its description.
2. Check that `tests-gate` and the other checks passed. For `astro`, Tailwind or `@tabler/icons`, also look at the preview: tests don't see the layout.
3. If `localize-links.test.ts` fails, `astro` and `@astrojs/markdown-satteri` differ. `npm ls @astrojs/markdown-satteri` must show one version, the one `astro` uses.
4. To fix something, make your own branch and pull request. Dependabot stops updating a pull request that someone else has pushed to.

## 3. A big (major) version

1. Check what else must move with it, and that the Node version in `.node-version` and the workflows is new enough (`npm view <package>@<version> engines`).
2. Install that one package, make the code changes, then run the checks in part 6.
3. For something visitors see, compare the pages before and after in all three languages, on a phone and a desktop width.

## 4. Decap CMS

`/admin` loads Decap from a web address, with a hash that proves the file wasn't changed.

1. Run `check_decap.py` (part 1) for the newest version. Read Decap's release notes since ours.
2. Get the hash of the new file:

   ```bash
   curl -fsSL https://unpkg.com/decap-cms@<version>/dist/decap-cms.js | openssl dgst -sha384 -binary | openssl base64 -A
   ```

3. In `public/admin/index.html`, change the version and `integrity="sha384-<hash>"` together. With a wrong hash, `/admin` stays empty.
4. Check `decap-server` too. It has an exact version in `package.json`. When you change it, compare `npm audit` before and after, check that local editing still works, and read what `docs/known-limitations.md` says about it.
5. Search for the old version number in the code and docs, and update what still applies.
6. Check `/admin` with `npm run dev:cms`, then on the preview. The add-ons in `public/admin/` depend on how Decap is built, and the automatic tests can't see that:
   - The «Οδηγός / Guide» link is in the top bar of Contents, Workflow and an open entry, not in the bottom-right corner.
   - The Workflow cards show their badges.
   - Reopening a translated draft shows the Greek text.
   - «In Review» shows neither on the Workflow board nor in an entry's Status menu.
   - A new «Εκδηλώσεις» entry has the event list. Local and preview builds without the Ticket Tailor key show a text box instead, so this may need the live site.
   - Signing in with GitHub works. The user does this; never enter a password.

Local editing doesn't cover the sign-in, the badges or the translated draft. List those for the user, and say so if they are still open.

## 5. Security alerts and `overrides`

`overrides` in `package.json` forces a version on a package that another package brings in. `docs/known-limitations.md` explains most of them and when they can go.

1. For an alert, find who brings the package in: `npm ls <package>`.
2. First try updating that parent. Add an override only when no parent version fixes it.
3. Test that the parent still works with the forced version, and add it to `docs/known-limitations.md`: why, and when to remove it.
4. On every visit, try each override: remove it, run `npm install` and `npm audit`. If nothing comes back and the tests pass, leave it out and remove its text from the docs.
5. No fix yet? Say whether the live site uses the package. Most are only used while building. Dismissing an alert is the user's decision.

## 6. Before you hand over

```bash
npm audit
npm test
npm run build
uv run --extra test pytest -q
```

- `git diff --stat` shows only what belongs to this update.
- `docs/developer-guide.md` and `docs/known-limitations.md` still match.
- Tell the user what changed, what you tested and what is left to check by hand. Then ask before you commit and open the pull request.
