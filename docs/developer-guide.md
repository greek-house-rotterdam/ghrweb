# Developer guide

What the developer does, and what to do when the site asks for help. The editors' side is in [editor-guide.md](editor-guide.md) (in Greek). Accepted gaps are in [known-limitations.md](known-limitations.md).

**Keep this current:** when a pull request changes how editors or the developer work, update this guide and the editor guide in the same pull request.

---

## How a change reaches the site

```
editor saves in /admin ─► pull request (cms/<collection>/<slug>)
                           ├─ translate.yml: deletions, translations, image shrinking, verify,
                           │                 content tests, tidy (deletes the bot's held runs),
                           │                 preview (waits for Cloudflare's build, posts the link)
                           ├─ content-review.yml: AI review (advice) and ai-gate (holds a
                           │                      post with a critical remark)
                           └─ Cloudflare: preview build (required check "Workers Builds: ghrweb")
editor sets Ready ─► auto-publish.yml turns on auto-merge ─► merged ─► Cloudflare deploys main
```

- Required checks on `main` (ruleset `main-protected`): `translate`, `verify`, `Workers Builds: ghrweb`, `ai-gate`.
- Only the admin (you) can bypass the ruleset: its bypass list has the organisation admins and the `admins` team. Keep it that way. Editors are in the `editors` team, with write access and no bypass.
- Content pull requests need no approval. Code pull requests need the developer's approval (decision D6, CODEOWNERS).
- Every pull request gets one status comment. Failures mention `ADMIN_MENTIONS` (repository variable, default `@PanoEvJ`).
- **`ai-gate` holds a post with a critical AI remark** (see "The AI gate" below).
- **Never commit content straight to `main`.** No workflow runs on a direct push: no translations, no checks. Deleting a published entry in Decap does exactly that, which is why `/admin` has no Delete button (see "Removing content" below).

### The AI gate (`ai-gate`)

A post the AI review finds a critical problem in can't go live, even when it's set to Ready. Critical means: harmful, hateful or discriminatory content, profanity, a private individual's phone number or home address, spam or scam links, investment advice, or content clearly unrelated to the association. Political and commercial content, and naming people, are not critical. The rules are the prompt in `.github/scripts/content_review.py` and the severity table in `docs/content-style-guide.md`; keep the two in line.

- `content-review.yml` runs on every pull request. After the review, it posts the commit status `ai-gate`, decided by `.github/scripts/ai_gate.py`: failure while a critical finding remains, success otherwise. A pull request that changes no content gets success.
- **It never blocks on an outage.** If the review can't run, `ai-gate` passes; the `review` job goes red and the status comment mentions the admins.
- **main's rules, for every draft.** The workflow takes `content_review.py`, `ai_gate.py` and the two guides from `origin/main` (with `git archive`), not from the branch. Decap drafts are never rebased, so an old draft is still reviewed by today's rules, and a pull request can't change the rules it's reviewed by. The status comment still comes from the branch's `pr_status.py`.
- **On the bot's commit too.** GitHub checks a pull request's newest commit, usually the translation bot's, where no review runs. The review job posts `ai-gate` on the bot's commit if it already exists; otherwise the `verify` job copies `ai-gate` from the editor's commit (after up to 60 seconds of waiting). One of the two always does it.
- **The card and the comment.** The Workflow card's Checks badge says «Held ✗» when `ai-gate` is the only failed check, and drops «Goes live automatically». The status comment's next step says the post is held.
- **Changing the rules** takes effect for every open draft at its next save, once merged to `main`.

## Content

### Importing or writing content in bulk

Use the `content-pipeline` skill (`.claude/skills/content-pipeline/`). Greek source files only. One pull request per page or topic. The pull request is merged by hand: auto-publish only reacts to Decap's Ready label.

### Page texts in code (`src/i18n/ui.ts`)

Decision D9: the home welcome, the About mission, the membership categories and **fees**, the activities intro, and the footer line stay in code.

- Change all three languages by hand; the bot doesn't translate `ui.ts`.
- The fees appear **only** on the Become a member page. Content entries (the FAQ) point there; keep it that way.
- The Greek House's opening hours are in three places: the Contact page (`contact.hours.*`), the FAQ entry `faq/gr/opening-hours.md`, and the Μπιζ Μπιζέ activity `activities/gr/biz-bize.md` (its `schedule` and its text). Change all three together.
- The mission's first paragraph is in two places: the About page's mission box (`about.mission.text`, three languages by hand) and the start of `about-sections/gr/mission-vision.md` (mission, vision, values; translated by the bot). Change both together.
- Use the glossary names (below).

### The translation glossary

`docs/tone-and-voice-guidelines.md` → "Terminology / Glossary" is read by the bot on every translation. Add names there before they spread. English: "Association of Greeks in the Netherlands", "Greek House in Rotterdam", "cultural group". Dutch: "Vereniging van Grieken in Nederland" (VvGiN), "Het Griekse Huis".

If an existing translation uses an off-glossary name and the Greek didn't change, the bot won't redo it. Correct the file and recompute its `translation_hash` with `translate.compute_source_hash` (see #96), or delete the translation file in a pull request, and the bot writes it again.

### Links inside content texts

Write links to pages of the site in Greek, as editors do: `[επικοινωνήστε μαζί μας](/gr/contact)`. The bot copies links unchanged, so the Dutch and English files also say `/gr/contact`. That is fine: when the site is built, a step in Astro's Markdown processing (`src/lib/localize-links.ts`, set in `astro.config.mjs`) rewrites the language at the start of every internal link to the language of the file's folder. A Dutch page links to `/nl/contact`, an English page to `/en/contact`. This works because an entry has the same file name and `url_slug` in all three languages.

- It rewrites only Markdown links that start with `/gr`, `/nl` or `/en`. External links, image paths (`/images/…`), anchors (`#…`) and raw HTML `<a>` tags stay as written.
- Nothing changes in the content files, so `translation_hash` and hand-corrected translations are not affected.
- To link to a page in another language on purpose, write the full address (`https://ghrweb.enosi-ellinon-ollandias.workers.dev/gr/contact`): full addresses are left alone.
- Tests: `src/__tests__/localize-links.test.ts`, which renders through the processor set in `astro.config.mjs`.
- `@astrojs/markdown-satteri` is a direct dependency only for this step. Keep it at exactly the version `astro` itself depends on, so only one copy is installed (`npm ls @astrojs/markdown-satteri`). Upgrade both together; the same test fails when they differ.

### A translation the bot keeps or flags

- Hand-corrected translations (text ≠ `translation_hash`) are kept when the Greek changes, and flagged in the status comment.
- Editors correct a **draft's** translation through the "Correct the English / Correct the Dutch" links in the status comment (#131). They open GitHub's editor on that file in the pull request's branch; the editor commits straight to the branch, and the correction counts as a hand correction like any other. `pr_status.py` builds the links (`edit_paths`, `render_edit_links`) from the content files that differ from `main`, once their Dutch and English files exist on the branch. Editor guide, section 5.
- To hand one back to the bot: delete that one file in a pull request (rewritten right away), or remove `translation_hash` (rewritten at the next Greek change).
- To freeze one: `translation_locked: true`.

## Removing content

| Goal | How | Result |
|---|---|---|
| Take a post off the site (editors) | «Απόκρυψη από τον ιστότοπο» on the Greek entry → Ready | Hidden in all 3 languages; reversible. Pages read through `getVisible()` (`src/lib/visible.ts`). |
| Discard a never-published draft | "Delete changes" on its Workflow card | Pull request closed; nothing on the site. |
| Delete a post's files | Pull request deleting the **Greek** file | `sync_deletions.py` removes its translations (#98). |
| Have one translation rewritten | Pull request deleting that **Dutch or English** file | Greek stays; the bot writes the translation again. |
| Erase text for good (personal data) | Rewrite git history (below) | Gone from the repository. |

Hiding is not erasing: the repository is **public**, and hidden or deleted text stays readable in files and history.

### Erasing something from the history

Only for real need (personal data, a secret). It rewrites `main` for everyone.

1. Hide the post first (immediate), so it leaves the site.
2. If it's a secret (key, token), **rotate it**: erasing doesn't make it safe again.
3. Rewrite with `git filter-repo` (e.g. `--path <file> --invert-paths`, or `--replace-text`), then force-push `main`. This needs the ruleset to allow it temporarily.
4. Ask GitHub Support to purge cached views of the old commits and pull requests if needed. Forks and clones keep their copies.
5. Tell editors to reload `/admin`.

### Rolling back the November 2026 content reset

Everything before the reset is at commit `40a3d54`, tag `before-drive-content` (on GitHub). `docs/content-reset.md` lists every removed entry and the `git checkout 40a3d54 -- <files>` command to restore one, through a pull request.

## When an alert arrives

### Issue "The live site is not updating"

From `nightly-rebuild.yml` (03:17 UTC). A production build didn't go live within 20 minutes. Usually the Ticket Tailor key: Cloudflare → ghrweb → Settings → Build → Variables and secrets → `TT_API_KEY`. Production builds stop on purpose when Ticket Tailor fails, so the live site stays as it was. The issue closes itself after a good nightly run.

### Issue "The content tests failed"

From the `content-tests` job (#95). A test that reads the real content failed on a pull request. It doesn't block publishing. Usually a test expects today's values: make it check the content's shape instead. Close the issue when fixed.

### Issue "Decap CMS needs an update"

From `decap-check.yml` (Mondays, 04:37 UTC). The Decap version in `/admin` is behind, or has a known security problem. Nothing is broken. A security problem is urgent, a newer version isn't. See "Upgrading Decap CMS" below. The check comments only when the result changes, and closes the issue once Decap is up to date.

If the check itself fails, it couldn't read our version, npm or GitHub's list of security problems. Run it again from the Actions tab; if it still fails, read the log.

### A post is held by a critical AI remark

The status comment mentions you, and the card shows «Held ✗». Nothing is live. Open the pull request and read the remark in section 4.

- **The AI is right:** nothing to do. The editor corrects the post and saves; when the review passes, the post goes live by itself if it's set to Ready. Help the editor if they ask.
- **The AI is wrong:** publish it yourself. First check that `translate`, `verify` and `Workers Builds: ghrweb` passed, because bypassing skips every check. Then, on the pull request, use "Merge without waiting for requirements to be met (bypass rules)". Only you can. If the same false alarm comes back, change the rules (see "The AI gate").
- **A pull request that stays "Expected — waiting for ai-gate":** its newest commit has no `ai-gate`, for example a pull request that was open when `ai-gate` became required, or one from a fork. Save the post again (or push a commit) to start a new review, or merge it yourself.

### "Workflows awaiting approval" on a pull request

Should no longer appear: the `tidy` job deletes the bot's own held runs within about 2 minutes (#94). If one remains, ignore or delete it. Never approve runs from forks.

### A pull request's `verify` fails at "Check events"

An event text isn't linked to one real event (#105). The status comment's «Εκδήλωση / Event» section says which problem:

- **Not a Ticket Tailor event:** usually an entry made outside `/admin` with a wrong ID, or an event that isn't on the live site yet. In the second case, re-run the job once the live site has rebuilt. It also happens when someone changes an entry whose event has since left Ticket Tailor (the dropdown shows it as "not found"). That entry no longer shows on the site, so discard the change.
- **Already has Greek text:** move the text into the existing entry and discard the draft («Delete changes» on its Workflow card).
- **The event was changed after the entry was created:** discard the change and create a new entry for the other event.

### A pull request's `verify` fails with "has no Greek source"

A Dutch or English file exists without its Greek file, usually after something was deleted straight on `main` (as in #99/#100). Remove the leftover translations in a pull request.

## Events (Ticket Tailor)

- Loaded at build time (`src/lib/ticket-tailor.ts`). Ticket Tailor webhooks call the Cloudflare deploy hook (secret `CF_DEPLOY_HOOK_URL`), so a change usually shows within minutes (confirmed 2026-11-20, #162). The nightly rebuild is the safety net.
- Every page of events is read. Ticket Tailor sends at most 100 per request; the loader asks again with `starting_after=<last ID>` while the answer has `links.next` (safety stop at 50 pages). A page that fails after three tries fails the whole load, so the site never shows half a list.
- Every event is a Ticket Tailor event; free ones get a €0 ticket (decision D11, 2026-12-09). Ticket Tailor needs a ticket type on every event, and hiding the ticket type marks the event as unavailable, so visitors can always book, even when booking is optional. During the pilot, a free event's title doesn't need to say that booking is optional; that may come later. The site has no events of its own (#175, not planned). It doesn't read ticket prices, so a free event's page shows «Αγορά εισιτηρίων» too.
- Lists: upcoming events soonest first, then past events most recent first, judged at build time (`src/lib/event-list.ts`). The home page shows all upcoming events in a row.
- Test events must stay unpublished in Ticket Tailor; published ones appear on the site.
- Event translations (`event-translations`) are keyed by the Ticket Tailor ID (`ev_…`), which is also the file name.

### Choosing the event in /admin (#105)

Editors pick the event from a dropdown; they never type an ID.

- The build writes two files from the events it loaded (`src/pages/admin/`, logic in `src/lib/admin-events.ts`, tests in `admin-events.test.ts`):
  - `/admin/events.json`: the ID, name and start of every event, already public on the events pages. The Ticket Tailor key never leaves the build.
  - `/admin/config-with-events.yml`: `public/admin/config.yml` with `tt_event_id` turned into a dropdown in all three event collections. Events with a Greek entry are marked; an entry whose event left Ticket Tailor keeps its ID as an extra "not found" option.
- `public/admin/index.html` points Decap at the generated file (`<link rel="cms-config-url">`). **Edit `config.yml`, never the generated file.** `admin.test.ts` keeps checking `config.yml`.
- Without events (no key, or Ticket Tailor unreachable: previews and local dev), the generated file equals `config.yml`, so the field is a text box with a hint to type the ID. `astro dev` always shows the text box. A production build has the dropdown, because it stops when Ticket Tailor fails.
- The `verify` job's step "Check events" (`.github/scripts/check_event_ids.py`) checks each Greek event text the pull request adds or changes:
  - an event is chosen;
  - no other Greek entry is for the same event;
  - the file name equals `tt_event_id`. Decap names the file when the entry is created and never renames it, so a changed event shows up here, and so does a second entry for one event (Decap names it `ev_…-1.md`);
  - the ID is in the live site's `/admin/events.json`, so GitHub needs no Ticket Tailor key.

  A problem blocks publishing and mentions the admins. The status comment's «Εκδήλωση / Event» section names the event, or says what is wrong (`pr_status.py events`). If the list can't be read, or is empty, it only warns. Entries the pull request doesn't touch aren't checked. So when an event leaves Ticket Tailor, its entry just stops showing on the site, and only a later change to that entry is blocked.

## Code rules that protect editors

- Pages and components read `news`, `activities`, `resources` and `faq` through `getVisible()`, never `getCollection()` (a test enforces it).
- The header and footer link News only while there is a post in that language (`hasNews()` in `src/lib/visible.ts`; `visible.test.ts` enforces it). Menu order and footer columns were agreed with the managers on 2026-11-17: no "Home" item on desktop (the logo leads home), FAQ in the top menu, white header, blue footer. (A gold header was tried the same day; the managers preferred white, and the yellow logo also disappeared on gold.)
- The Greek House logo (`public/images/logo.jpg`) is the managers' «Logo_blue_yellow_01», scaled down to 320 × 320 pixels. It shows at 64 pixels in the header and the phone menu, and 96 in the footer: the managers asked for a larger logo on 2026-11-18 (#197). Scale a new one down the same way: every page loads it.
- The home page hero shows the association's logo (`vvgn-logo.png`) and "The cultural group of the Association of Greeks in the Netherlands" (`home.hero.union`), linking to About. The managers asked for it so the link between the Greek House and the association stays visible. The badge is transparent around its ring text, so it sits on a white disc.
- Tests that read real content check its shape, never its current values (#88, #90 broke such tests).
- `ui.ts` changes need all three languages.
- Greek has two codes. The site's own code is `gr` (URLs, content folders, `ui.ts`). Pages declare the standard code `el` (`<html lang="el">`), written through `htmlLang()` in `src/i18n/utils.ts`. Browsers drop the accents from Greek capitals (the menu, footer titles) only with `el`. Any new `lang=` or `hreflang=` in a page goes through `htmlLang()`.
- **One line between sections.** Where two full-width parts of a page meet, there is exactly one 4px black line, drawn by the upper part: the header and every `<section>` have `border-b-4 border-black`, except the last section, because the footer's `border-t-4` is there. Never put `border-t-4` or `border-y-4` on a section: when a section above it hides (the home page's news and events hide while empty), the lines double or go missing. The last section must always show. `section-lines.test.ts` enforces the first part.
- **Raised = clickable, flat = read (#122).** Only links and buttons have the hard offset shadow and press in. `<BrutCard href=…>` is a link card; without `href` it is static: `variant="rule"` (default, cards in grids) or `variant="slab"` (one framed, tinted box with a thick left bar). Never wrap a card in your own `<a>`. `cards.test.ts` enforces this.
- **A card that shortens a text links to the whole text.** A card that shows an excerpt (`descriptionOrExcerpt()` or `excerpt()`, cut with «…») is a link card to the entry's own page. Otherwise the rest of the text, such as links and contact details, can't be reached (this happened on «Χρήσιμες Πληροφορίες»). News, activities and resources each have a page per entry, at the file name or the optional short address `url_slug` (`src/lib/entry-path.ts`). `cards.test.ts` enforces this.
- **Rows that scroll sideways** (the home page's «Επερχόμενες Εκδηλώσεις» and «Δράσεις») use `src/components/CardRow.astro`: heading in the `heading` slot, link cards inside. It never moves by itself. The arrow buttons need its script and stay hidden until the row is wider than the screen; phones swipe. Its inner space keeps the cards' shadow and focus outline from being cut off; keep it if you restyle. The scroll math is in `src/lib/card-row.ts`, tested in `card-row.test.ts`.
- **History photos go inside the history pages, not on the timeline (#200).** A timeline card (`src/content/history-milestones/`) shows the year, the title and «Read more», never a photo; it has no `image` field. The photo goes in the Greek body of the page the card links to (`src/content/history-sections/gr/<slug>.md`, via `linkedSection`), as an image followed by an italic caption line, and the translation bot carries it into Dutch and English. A card with a photo but no page gets a page of its own, even one holding only the photo: the page shows its title as the heading, and the managers add text later. Neither collection is in `/admin`; you change them by pull request. `history.test.ts` and `site.test.ts` check that no card has a photo, that each card links to its page once the page exists in that language, and that each page shows its photos. `test_content_hashes.py` (run by `content-tests` after the bot) checks that the bot's Dutch and English text keeps every photo of the Greek.
- **Documents** (PDFs, such as the association's chronicle 1946–1996 on the History page) live in `public/documents/` and are listed in `src/lib/documents.ts`. Not in `public/images/`: the content pipeline treats that folder as images. Only the developer adds them. `documents.test.ts` checks that each file exists, is a PDF and is at most 25 MiB (the most Cloudflare Workers serves).
- Every label, hint and validation message in `/admin` is Greek, then ` / `, then English (`admin.test.ts` checks it). Decap's own buttons stay in English: its Greek translation is poor ("Saving…" becomes «Εξοικονόμηση…») and the editor guide names the English buttons.
- The membership page has no application form, on purpose (#115): the managers send the form to people who get in touch. `membership.test.ts` fails if a Google Form link appears in the code or the site settings. Ask the managers before changing this.
- Keep `/admin` without Delete and Publish buttons (`delete: false`, `publish: false`; tests enforce both). Your account may skip the ruleset, so either button would bypass the translations and checks. Publish with Ready, like editors; in an emergency, merge on GitHub.
- The Workflow card badges come from `public/admin/workflow-badges.js` (tests in `src/__tests__/workflow-badges.test.ts`). The "AI review" badge (#135) reads the review section of the PR's status comment, the base64url JSON in `<!-- pr-status:begin review … -->`. If you change that section's format in `pr_status.py`, update `reviewSummary()` too. Major and minor findings are advice only. A critical finding mentions the admins and holds the post through `ai-gate`; the card then shows «Held ✗» (`GATE` in the script must match the status name).
- The «Οδηγός / Guide» link in `/admin`'s top bar, on every page, comes from `public/admin/guide-link.js` (tests in `src/__tests__/guide-link.test.ts`, which run in `happy-dom`, a browser imitation used only by tests). It depends on Decap's layout: after any Decap upgrade, check that it sits in the top bar of Contents, Workflow and an open entry. If it shows as a button in the bottom-right corner there, the script no longer finds the bar.
- `/admin` shows only «Draft» and «Ready». `public/admin/hide-in-review.js` (tests in `src/__tests__/hide-in-review.test.ts`) hides Decap's «In Review» status, which nothing here uses: the middle column of the Workflow board, and «In review» in an entry's Status menu. Decap has no setting for its statuses, so the script finds them by their English text, and `config.yml` must keep Decap's interface in English. A post already labelled `decap-cms/pending_review` keeps its column, so it never vanishes from the board. After any Decap upgrade, check the Workflow board and an entry's Status menu: if «In Review» shows with nothing in it, the script no longer finds it.
- `/admin` starts Decap by hand (`window.CMS_MANUAL_INIT`), after `public/admin/open-own-language.js` patches the GitHub backend. Without it, reopening a translated draft opens the English file, because Decap opens the alphabetically first `.md` file on the branch (#126). The patch depends on Decap internals: after any Decap upgrade, reopen a translated draft and check that the Greek shows.

## Updating packages

| What | Who watches it | What you do |
|---|---|---|
| Small npm and Python updates, all GitHub Actions updates | Dependabot, every Monday, one pull request per group (`.github/dependabot.yml`) | Look at it and merge |
| Security fixes | Dependabot, as soon as a fix exists | Merge soon |
| Big (major) npm and Python versions | Nobody: run `npm outdated` now and then | Skill `update-dependencies` |
| Decap CMS in `/admin` | `decap-check.yml`, every Monday: issue "Decap CMS needs an update" | Skill `update-dependencies` |
| `decap-server` (local editing only) | The same check mentions it, but opens no issue for it alone | Together with Decap |

- New versions wait 3 days before Dependabot or the Decap check offers them, in case a bad release is withdrawn. Security fixes don't wait.
- Merging publishes the live site, so check `tests-gate` and the preview first.
- Dependabot pull requests don't get our GitHub secrets. They don't need them: they change no content, so nothing is translated.
- The skill is in `.claude/skills/update-dependencies/`. It also covers security alerts without an automatic fix and the `overrides` in `package.json`.

### Upgrading Decap CMS

`/admin` loads Decap from a web address in `public/admin/index.html`, at an exact version and with a hash that proves the file wasn't changed. Dependabot can't see it there. To upgrade, follow part 4 of the skill: change the version and the hash together, look at `decap-server`, then check `/admin` by hand, including a real GitHub sign-in. To run the check yourself: `uv run python3 .github/scripts/check_decap.py`.

## Domain

The site is at `ghrweb.enosi-ellinon-ollandias.workers.dev` until it moves to a new domain of its own (#205). It won't move to the association's old domain, `vvgn.eu`: on 2026-11-20 the managers decided to leave it, because nobody can reach its registration (TransIP) or Bluehost (its DNS, the old site and the `@vvgn.eu` email). Don't plan work on `vvgn.eu`.

When #205 is done, this section records where the new domain is registered, where its DNS is, when it renews, and who has access (roles, never passwords). The association holds the domain, in an account it owns with two board members, so it can't be lost the way `vvgn.eu` was.

## Planned work: GitHub issues

The backlog is the open [GitHub issues](https://github.com/greek-house-rotterdam/ghrweb/issues) labelled `enhancement`.

- Open an issue for each agreed feature or follow-up: what, why, and "done when".
- A pull request that finishes an issue says `Closes #N` in its body, so merging it closes the issue. One that does part of the work says `Part of #N`.
- Close an issue you decide not to do, or a settled decision, with a comment giving the reason. Don't delete issues.
- The repository is public: no secrets, account details or personal data in issues.

The alert issues opened by workflows ("The live site is not updating", "The content tests failed", "Decap CMS needs an update") are not backlog; see [When an alert arrives](#when-an-alert-arrives).

## Secrets and settings

| Where | Name | What |
|---|---|---|
| GitHub secret | `GEMINI_API_KEY` | Translation and AI review |
| GitHub secret | `CF_DEPLOY_HOOK_URL` | Nightly rebuild |
| GitHub variable | `ADMIN_MENTIONS` | Who failures mention |
| Cloudflare build variable | `TT_API_KEY` | Ticket Tailor events (production and preview) |
| Repository settings | Allow auto-merge; approval for all outside contributors | Auto-publish; forks stay blocked |
