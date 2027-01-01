# Known Limitations

Limitations of the publishing pipeline (Decap CMS → pull request → GitHub Actions → Cloudflare) that we know about and accept for now. Each entry says what happens, what to do about it, and whether it has been seen in practice.

Update this file when a limitation is fixed or a new one is found.

_Last updated: 2026-11-20_

## Images

**How it works:** the Content Pipeline workflow (`.github/workflows/translate.yml`) handles images in `public/images/` that the PR adds or changes:

- The `translate` job shrinks images over 2560 px on either side or over 2 MB. They are resized to fit 2560×2560 and keep their filename and format, so links to them keep working.
- The `verify` job, a required check, blocks publishing for an image in a format other than JPEG, PNG or WebP, a file that can't be read as an image, or a file still over 5 MB after shrinking. The PR's status comment lists the files in its Images section.

### A replaced image may keep blocking publishing

If an editor uploads an image the site can't use (for example a HEIC file) and then picks a different image in Decap, the first file probably stays on the PR branch. The check looks at every image the PR adds, so it keeps failing and the notice stays.

- **What to do:** the admin deletes the file from the PR branch: on GitHub, open the PR's branch, find the file under `public/images/`, and delete it. The status comment tells the editor the admin will help if the message doesn't go away.
- **Status:** not tested. We don't know yet whether deleting the file in Decap's media library removes it from the PR branch.

### Large PNG photos may stay over 5 MB

PNG files are only compressed losslessly, because the format is kept. A photo saved as PNG can still be over 5 MB after resizing to 2560 px, and then it blocks publishing.

- **What to do:** save photos as JPEG. PNG is fine for graphics, logos and screenshots.

### Photos that don't need shrinking keep their EXIF data, including GPS location

Re-encoding drops EXIF metadata, so shrunk photos lose it. Photos that are already within 2560 px and 2 MB are committed exactly as uploaded, including any GPS location the phone recorded.

- **What to do:** nothing automatic yet. Editors can turn off location for the photo on their phone before uploading. A possible fix is to strip metadata from every uploaded JPEG.

### Animated images aren't shrunk

Animated WebP and PNG files are skipped by the shrinking step, because re-saving would keep only the first frame. They are still checked, so one over 5 MB blocks publishing.

### Only images the PR adds or changes are checked

Images already on `main` are not checked again. To check all of them locally, run `python .github/scripts/image_qa.py` from the repo root (with the dependencies in `pyproject.toml` installed).

## Translations

Editors write every entry in Greek; `/admin` only offers new entries in the Greek collections. Dutch and English are generated from the Greek, and editors can still open them to fix a translation.

### A kept translation may be out of date, and the flag only shows on GitHub

When the bot writes a translation it also stores `translation_hash`, a fingerprint of the text it wrote. If an editor later corrects the Dutch or English by hand, the text no longer matches it. When the Greek then changes, that translation is **kept**, not re-translated: its text stays, its `source_hash` is brought up to date, and the PR's status comment lists the file under Translation (the job log has a `Kept a hand-corrected translation` warning). The list mentions nobody and is not cleared by later runs; kept files from several runs are collected in it. Shared fields (image, date, order, ...) are still synced.

- **Limitation:** a kept translation may no longer match the new Greek until someone updates it by hand in `/admin`. It stays "hand-edited", so the next Greek change keeps it again and flags it again. Nothing re-translates it unless the admin removes `translation_hash` from the file (or deletes the file), which hands it back to automatic translation.
- **Limitation:** the flag shows only on the PR on GitHub, which editors may not read. The notice is Greek and English, but there is no sign in `/admin`.
- **Files without `translation_hash`** (unknown history, or the field was removed) are re-translated when the Greek changes, so a fix to such a file is lost. The existing Dutch and English files were given a `translation_hash` from their content at the time A9 was added, so a fix made after that is detected.
- **Locked files** (`translation_locked: true`, added by the admin; there is no checkbox in the CMS) are never re-translated, with or without a hash, and are not flagged.
- **Edge case:** if a run is cancelled by a newer save after the bot pushed but before the list was recorded, it can be missing, because the next run sees the current `source_hash` and does not flag the file again. It is recorded before the push to keep this window small.

### Correcting a draft's translation happens on GitHub, in the raw file

`/admin` shows only the Greek version of a draft. So the status comment links to GitHub's editor for the draft's Dutch and English files ("Correct the English", "Correct the Dutch", #131). The links appear once the translations exist on the branch.

- **The editor sees the whole file**, including the lines between the `---` lines. Title, description, schedule and FAQ question and answer live there, next to `source_hash`, `translation_hash`, `date` and the other fields. The editor guide says which lines to change. A broken line (for example an unquoted `: ` in a title) or a deleted `source_hash` makes the translate job fail, and the status comment mentions the admins.
- **"Create a new branch" opens a second pull request** with only the correction, outside the draft. The guide says to choose "Commit directly to the … branch". If it happens, close the second pull request and make the correction again on the draft's branch.
- **Links for at most 5 entries per pull request.** A Decap draft has one entry. A bulk pull request (content-pipeline skill) gets links for its first 5 entries only, because encoded Greek names make the links long and the comment has a size limit.
- **Branches made before #131 get no links** until their next save from `/admin`, which rebases them onto `main`. They run their own older `pr_status.py`.
- **Decap rebases the draft's branch when the editor saves again.** The bot's commits survive that, so an editor's commit made on GitHub should too. Not yet tested in practice.

### A description added later does not reach a kept or locked translation

The description is optional. Without one, the site shows the first 200 characters or so of the text instead (cards, search results, link previews), and the bot adds no description to the Dutch and English files. If an editor adds a description to the Greek later, or removes it, the translations follow on the next run, except for the two cases below.

- **Limitation:** a translation that is *kept* (corrected by hand) or *locked* keeps its own fields. If the Greek gets a description later, a kept or locked file does not get one, and the site shows the start of its text. The reverse works for a kept file: if the Greek description is removed, the description is removed from the kept file too. A locked file keeps its description.
- **What to do:** add the description by hand in `/admin` to that Dutch or English entry, or remove `translation_hash` from the file so the bot translates it again.
- **Status:** covered by tests, not seen in practice.

### The job fails on a Dutch or English source file

Entries are written in Greek. If a PR changes a Dutch or English file that has no `source_hash`, it looks like a source, and the "translate" job fails with a message naming the file: create the entry in the Greek collection instead. A file like that with `translation_locked: true` is a hand-written translation and is skipped. The status comment says why in plain Greek and English and shows the message from the job log.

### A hand-written Dutch or English file without `source_hash` stops the job

On every run the Greek entry's image, date, order and other non-text fields are copied to its Dutch and English files, locked or not. The lock only protects the translated text. The text itself is translated again only when the Greek text changes.

A Dutch or English file that has no `source_hash` and no `translation_locked: true` counts as hand-written. Instead of overwriting it, the "translate" job fails with a message naming the file. The status comment shows "Translation did not finish" with the reason.

- **What to do:** the admin reads the message in the status comment, then either adds `translation_locked: true` to the file to keep it as it is, or deletes that one file in the pull request (or adds the `source_hash` from the message) to have it generated again from the Greek. Deleting a Dutch or English file only makes the bot write it again; the Greek post stays.

## Checks and notices

### A failure after the bot's commit shows as "waiting", not as a red ✗

The `translate` job pushes the translations (and shrunk images) as a bot commit, which becomes the PR head. If the `verify` job then fails, that commit never gets its `translate`/`verify` statuses. GitHub shows "Expected — Waiting for status to be reported" instead of a red ✗. Publishing is still blocked, and the PR's status comment says what failed. The failed run is attached to the editor's commit just before.

### A crash in the image step shows as "Translation did not finish"

The status comment has no separate message for a crash in "Optimize changed images" (a bug, not a bad image): it shows "Translation did not finish: a technical problem came up". The run log shows the step that actually failed.

### The bot's commits create runs that wait for approval

First seen on 2026-10-07: GitHub creates Content Pipeline and Content Review runs for the bot's own pushes and holds them as "action_required" (awaiting approval). This happens because the repository requires approval for every outside contributor's runs, and the bot isn't a collaborator. They aren't needed and don't block publishing. Don't approve them: they would only check the bot's commit again, which has no new content.

Since 2026-11-15 the `tidy` job in `translate.yml` deletes these held runs on the bot's commit, so the "workflows awaiting approval" box goes away within about two minutes. If one still shows, it appeared after the job stopped looking; ignore it or delete it in the Actions tab.

### Content tests report, they don't block

Since 2026-11-15 the tests that read the real content (`src/__tests__/site-settings.test.ts`, `.github/scripts/tests/test_content_hashes.py`) also run on every pull request, after the bot's commit (the `content-tests` job in `translate.yml`). If one fails, the pull request can still be published, and an issue "The content tests failed" mentions the admins. It doesn't block, because a broken test is the developer's problem, not the editor's. New tests that read the content must check its shape, never its current values.

### `test-python` fails on a pull request that changes both code and existing Greek text

`test.yml` runs only when a pull request changes code (`.ts`, `.astro`, `.py`, `public/admin/`, …). It runs every Python test on the developer's own commit, before the bot has translated. So `test_content_hashes.py` finds Dutch and English files whose `source_hash` no longer matches the changed Greek text, and `test-python` fails. The bot's commit gets no usable `test.yml` run (see "The bot's commits create runs that wait for approval"), so the red ✗ stays on the older commit.

It isn't a required check, and the same test runs again after translation, in the `content-tests` job: that's the result that counts. To turn `test-python` green, push one more commit after the bot's, one that changes no existing Greek text: the run checks the whole pull request again. Editors' pull requests change no code, so they never hit this. First seen on #139.

### The AI gate lets a post through when the review can't run

`ai-gate` holds a post only for a critical finding the review actually reported. If Gemini is down, the key is wrong, or the review crashes, `ai-gate` passes, so an outage never stops every post. The `review` job goes red and the status comment mentions the admins, but a post set to Ready goes live unchecked.

### A private phone number or address holds the post

The rules count an individual's private phone number or home address as critical, so an event post with "call Maria at 06-…" is held until the number is removed or the admin publishes it. Whether posts may include organisers' contact details is an open question for the managers (#135). The association's own contacts, a venue's address and a business's public website are fine.

### Pull requests without `ai-gate` wait

GitHub requires `ai-gate` on a pull request's newest commit. A pull request that was already open when `ai-gate` became required, or one from a fork (its token can't post statuses), has none and waits ("Expected"). A new save starts a review that posts it; the admin can also merge it by hand.

### The AI decides what's critical, and can be wrong both ways

The gate is only as good as the review. A false alarm holds a post until the editor rephrases it or the admin publishes it; a missed problem goes live. The admin is mentioned on every critical finding.

### Translations aren't reviewed separately

Content Review only reviews the files in the editor's own commits. The bot's commit gets the same result carried over ("translations not separately reviewed"), so the AI never reviews the generated Dutch and English text. The same goes for `ai-gate`: it reflects the Greek text, and a hand-corrected translation only in the save that changed it.

### Taking a post down: hide it, don't delete it

Tested on 2026-11-15 (#99): deleting a published entry in /admin commits straight to `main`, without a pull request, and removes only the Greek file. Its Dutch and English pages stay live, and every later content pull request fails `verify`. Editors without permission to skip the "pull requests only" rule are most likely refused instead.

So /admin has no Delete button. Editors switch on «Απόκρυψη από τον ιστότοπο» (Hide from site) on the Greek entry and publish as usual; the post disappears in all three languages and can be brought back by switching it off. Actually deleting files is left to the developer, through a pull request (deleting the Greek file removes the translations, #98).

**Hidden is not erased.** The repository is public: a hidden (or deleted) post stays readable on GitHub, in the file or in the history. For something that must really go, such as personal details posted by mistake, the developer rewrites the git history.

### Auto-publish: Ready is the only way to publish

When an editor sets a post to Ready, the PR gets the label `decap-cms/pending_publish`. The `auto-publish.yml` workflow then turns on GitHub auto-merge (squash), and the post goes live by itself once `translate`, `verify` and `Workers Builds: ghrweb` pass. Moving the post out of Ready turns auto-merge off again.

- **No Publish button (since 2026-11-15).** Every collection has `publish: false`. Decap's Publish button was harmless for editors, but the admin account may skip the ruleset, so its Publish could merge a post before the bot had written the translations (the same gap the delete test showed on #99).
- **It needs two repository settings.** "Allow auto-merge" must be on. Until it is, the workflow prints a warning, ends green and the status comment says auto-publish is not available yet and mentions the admins, who merge the pull request on GitHub. "Automatically delete head branches" is also needed, so Decap can edit the same entry again after a merge made by a person, such as Decap's Publish (it is already on).
- **The workflow deletes the post's branch itself.** GitHub's "Automatically delete head branches" skips merges made with the workflow token (seen on #83), and Decap can't save the same post again while its old branch is still there. So after turning auto-merge on, the job waits up to 30 minutes for the merge and then deletes the `cms/...` branch. If the checks take longer, the branch stays until the nightly cleanup, and saving that same post again fails until then.
- **Only Decap's PRs.** The workflow only handles PRs from `cms/*` branches in this repository. A PR opened by the content-pipeline skill or by hand is merged by hand.
- **A save after Ready keeps auto-publish on.** The new save runs the checks again, and the post goes live when they pass. To hold it back, move the post out of Ready.
- **Merges made this way don't start GitHub workflows on `main`.** Cloudflare builds `main` through its own GitHub connection, so the deploy still runs.

### The PR status comment

Each content PR has one status comment (`.github/scripts/pr_status.py`) with Translation, Images, Preview, AI review, Publishing (whether auto-publish is on) and a next step. PRs that change no content, no images and no site settings (`src/data/`) get none.

- **The AI review badge on the Workflow card reads this comment** (#135). If the comment is missing, or more than 10 comments were added after it, the card shows no AI review badge. The badge shows the remarks; what holds a post is the `ai-gate` check, which the Checks badge shows as «Held ✗».
- **A draft made before the AI gate shows the old texts in its status comment** ("doesn't block publishing") even while `ai-gate` holds it, because each branch runs its own copy of `pr_status.py`. The card's «Held ✗» and the `ai-gate` check are right; the comment's texts update only on a branch made after the change.
- **A draft made before #135 shows the old texts and doesn't mention the admins on a critical finding** until its next save in `/admin`, because each branch runs its own copy of `pr_status.py`. Its badge still shows the right colour.

- **Edits don't notify.** GitHub's docs don't say whether an @mention added by editing a comment notifies, so the pipeline never relies on it. When a failure appears that the admins haven't been told about, the comment is re-created (new one first, then the old one deleted) with a `cc @admins` line: a new comment notifies the mentioned admins and emails the PR author. While the failure persists, later updates edit the comment in place and don't notify again. If the failure goes away and comes back, it notifies again. The comment's link changes when this happens.
- **A rare lost update is possible.** Parallel jobs read the comment, change their own section, write it back, wait two seconds, re-read and retry (up to 5 times) if their section is gone. A writer whose read is older than that window can still overwrite another job's section without noticing. The affected section is rewritten by that job's next run; the Preview section is rewritten by the next Cloudflare comment edit.
- **The Preview section comes from two places (#127).** After each save, the `preview` job in `translate.yml` waits up to 15 minutes for Cloudflare's "Workers Builds: ghrweb" check run on the PR's latest commit, then posts its link. `preview-status.yml` does the same from Cloudflare's PR comment, as a fallback; it runs from `main`, so a change to it only takes effect after it is merged. Until one of them finds a finished build, the section says "building". If the build fails or takes longer than 15 minutes, it stays that way until the comment arrives or the next save; the Workers Builds check shows the failure.
- **The comment is not essential.** A failure to update it only logs a warning; it never fails a check. In that case it can be missing or out of date.
- **AI review notes can go stale** for a file that was reviewed in an earlier commit: each note shows the short commit it refers to.

### Local CMS works in file mode only

`package.json` pins `simple-git` to 4.x through `overrides`, because 3.x has security advisories with no 3.x fix. `decap-server` (even 3.11.3) still expects simple-git 3, and its **git mode** (`MODE=git npx decap-server`) crashes on start with "`(0, l.default) is not a function`". The default **file mode**, which `npm run dev:cms` uses, works: local edits are written straight to `src/content/`.

- **What to do:** use `npm run dev:cms` as documented. Drop the pin once `decap-server` supports simple-git 4.
- **Status:** both modes tested on 2026-10-07.

### `decap-server` is held at 3.11.3, with joi swapped in

`decap-server` runs only on your own computer (`npm run dev:cms`). Nothing on the live site uses it. Two more pins keep `npm audit` free of its warnings:

- **`decap-server` is pinned to exactly 3.11.3.** `npm audit fix` offers 3.11.6, but that is not a fix. From 3.11.4 on, `decap-server` is a thin wrapper around `@decap/cli`, which still uses `@hapi/joi`. It also adds about 60 packages, including zod 3, which has its own high warning that only zod 4 fixes. Result: 4 high warnings instead of 3.
- **`@hapi/joi` is replaced with `joi` 17.13.9 through `overrides`.** `@hapi/joi` is the old name of `joi`, is no longer maintained, and has two high advisories with no fix. `joi` 17.13.9 is the same library under its new name, with both fixed. `decap-server` uses joi to check every request it receives; those checks behave as before.
- `body-parser`, which `decap-server` gets through Express, moved to 1.20.9 in `package-lock.json`. No pin is needed: Express already allows that version.

- **What to do:** when you upgrade `decap-server`, run `npm audit` before and after, and check that `/admin` still works with the local backend. Drop the `@hapi/joi` override once `decap-server` no longer uses `@hapi/joi`.
- **Status:** tested on 2026-11-17. `npm audit` showed 0 warnings. With `npx decap-server` and `astro dev`, `/admin/index.html` logged in through the local backend, opened an entry and saved a change to it. The API returned 200 for valid requests and 422 for invalid ones.

### `svgo` gets newer helper packages than it asks for

`svgo` shrinks SVG images. Astro installs it, but this site does not switch it on, and nothing on the live site uses it. Its helper packages `css-what` 7 and `domutils` 3 have security warnings that are fixed only in `css-what` 8.1.0 and `domutils` 4.1.0. The newest `svgo` (4.1.0) still asks for the old ones, so `overrides` in `package.json` gives it `css-what` 8 and `css-select` 7, which brings `domutils` 4.

- **What to do:** remove the `svgo` override once `svgo` itself asks for `css-select` 7 and `css-what` 8.
- **Status:** tested on 2026-12-27 with `svgo` 4.1.0. It gave exactly the same output with the old and the new packages for 6,241 SVG files.

### The Decap check doesn't see every library inside Decap

Decap comes as one ready-made file. The weekly check looks up known security problems for `decap-cms` and the `decap-*` packages in it. It can't check the other libraries built into that file, because npm doesn't say which versions were used. It does report every newer Decap version, and that is how fixes in those libraries reach us.

- **What to do:** don't leave the issue "Decap CMS needs an update" open for long, even when it lists no security problem.

### `npm install` warns that install scripts were skipped

npm 11.21 (the version tested) skips install scripts unless `package.json` approves them (`allowScripts`). It lists `esbuild`, `fsevents` and `workerd`. None of them needs its script here. `esbuild` and `workerd` find their prebuilt program without it. `fsevents` ships already built. Tests, `astro build`, `esbuild` and `workerd --version` all work without the scripts. The GitHub Actions workflows use Node 22, whose npm still runs install scripts.

- **What to do:** nothing. If a later version of one of these packages fails because its script didn't run, approve it with `npm install-scripts approve <package>`.

### Pushing straight to `main` skips every check

All workflows run on pull requests only. Content pushed straight to `main` isn't translated and its translations go stale, with no alarm. To recover, open a small PR that saves the source file again.

## Page addresses

### The old site at vvgn.eu stays up, outside our control

Nobody can reach `vvgn.eu`'s registration (TransIP) or Bluehost, where its DNS, the old site and the `@vvgn.eu` email live. So the old site keeps running as long as someone pays Bluehost, with outdated information. Its old links, such as the chronicle PDF, don't lead to the new site.

- **What to do:** share only the site's own address (today `workers.dev`, later the new domain, #205). We can't change the old site or the `@vvgn.eu` email.
- **Possible fix:** if the domain is ever recovered through the registrar or the `.eu` registry, redirect it to the new domain (#205, "What happens to vvgn.eu").

### Changing a short address breaks the old short link

A news, activity or resource («Χρήσιμες Πληροφορίες») entry can have a short address (`url_slug`). The address that comes from the file name always redirects to it (`src/lib/entry-path.ts`), but an earlier short address does not. If an editor shares `…/news/pascha-2026` and later changes the short address, that link shows "page not found".

- **What to do:** don't change a short address after it has been shared. The field's hint in `/admin` and the editor guide say so.
- **Possible fix:** keep a list of earlier short addresses on the entry and serve a redirect for each.

### Raw HTML links in a text keep their language

Links in content texts lead to the reader's language: `/gr/contact` in a Dutch text becomes `/nl/contact` when the site is built (`src/lib/localize-links.ts`). This works only for Markdown links (`[text](/gr/contact)`). Astro's Markdown processor keeps raw HTML as text, so `<a href="/gr/contact">` in a Dutch text still leads to the Greek page.

- **What to do:** write links in Markdown. `/admin` does this when an editor adds a link. No content uses raw HTML links today.

## Site settings

Board members, contact details and form links are stored in `src/data/*.yml` and edited in `/admin` under "Ρυθμίσεις ιστότοπου". They are the same in every language, so nothing is translated. A PR that only changes them has nothing to translate: the `translate` and `verify` checks still report, and the status comment says "Nothing to translate". `src/data/` has no code owner, so editors publish settings without developer review.

### A wrong value that is still valid goes live

The build checks the format (an email looks like an email, a link starts with `https://`, a board role is one of the known roles). It cannot know that an address or a name is wrong. Nobody reviews settings before they are published.

- **What to do:** editors check the preview before they publish. The preview of a settings entry is the site's home page, so open the page that shows the setting (About, Contact or Become a member).

### A badly formed value blocks publishing, and only the build log says why

A value that fails the check makes the Cloudflare build fail, so `Workers Builds: ghrweb` fails and Publish is blocked. The Workflow card shows "Checks ✗". The reason is in the build log: it names the file and the field.

- **What to do:** the admin opens the build log from the PR and tells the editor what to fix. Decap's own checks (patterns on the fields) stop most mistakes before saving.

### Comments in the YAML files are lost on the first CMS save

Decap writes the whole file again when an editor saves. The explanatory comments at the top of `src/data/*.yml` disappear. The data is not affected.

### Some fixed numbers and names still live in the code

`about.board.intro` says the board has 5 members and `about.kvk` holds the KVK number, both in `src/i18n/ui.ts`. If the board grows or shrinks, that sentence has to be changed in code. The Ticket Tailor address in `src/pages/[lang]/events/calendar.astro` is also fixed.

### Not yet tested in the live editor

The settings collection was checked against the Decap 3.16.3 source and in tests, not yet by saving in `/admin`. On the first real edit, check that the PR branch is `cms/settings/<file>`, that its Workflow card shows the badges, and that the file keeps the same keys.

## Events (Ticket Tailor)

The site fetches events from Ticket Tailor while Cloudflare builds it (`src/lib/ticket-tailor.ts`), with up to three tries.

### A broken Ticket Tailor key stops live-site updates

When Ticket Tailor can't be reached during a **production** build (an outage, or a missing, wrong or revoked `TT_API_KEY`), the build stops on purpose. Cloudflare keeps the current live site, events included, rather than publishing an empty events page.

- **While it lasts, merged posts don't appear on the site,** although their PRs show as merged and their cards leave the Workflow board.
- **A short outage fixes itself** with the next build: the nightly rebuild or the next merge.
- **A broken key doesn't.** The nightly rebuild checks `/build.json` on the live site. If no new build went live within 20 minutes, it opens the issue "The live site is not updating", which mentions the admins, and fails. It closes the issue once a later run goes live. So a frozen site is noticed within a day.

### A free event's page says «Αγορά εισιτηρίων»

Free events are Ticket Tailor events with a €0 ticket (decision D11). The site doesn't read ticket prices, so their page shows the same «Αγορά εισιτηρίων» / "Buy tickets" button as paid events. Visitors can also always book on Ticket Tailor's own page and in the calendar view: we found no Ticket Tailor setting that removes the choice. During the pilot, nothing on the page has to say that booking is optional; a line in the event's title may come later. Fixing the button means reading the ticket types' prices in `src/lib/ticket-tailor.ts` and choosing a different button text for free events.

### PR previews may show no events

Preview builds don't stop when Ticket Tailor can't be reached: they warn in the build log and build without events, so editors can keep working. An empty events page on a preview is therefore not a sign of a problem with the post.

### If a Ticket Tailor webhook fails, a change waits for the daily rebuild

New, sold-out or cancelled events show up with the next build. Ticket Tailor's event webhooks call the deploy hook, so that is usually within a few minutes, and `/admin` and the editor guide say so. Confirmed on 2026-11-20 (#162): Cloudflare's build list showed four deploy-hook builds on 2026-11-18 with no Nightly rebuild run behind them.

If a webhook call fails, the change waits for the nightly rebuild, the safety net. It is scheduled for 03:17 UTC, but GitHub starts it hours late: in November 2026 it ran between 10:30 and 12:00 UTC. Ticket Tailor turns off a webhook that has failed for 10 days. If events stop appearing within minutes, check Ticket Tailor → Settings → API → Webhooks → History, or look for "deploy hook" builds in Cloudflare's build list (the nightly rebuild uses the same hook, so compare with its run times on GitHub). GitHub pauses scheduled workflows after 60 days without repository activity; "Run workflow" on the Nightly rebuild page restarts it.

### The event dropdown in /admin shows the last build's events

The dropdown (#105) and the `verify` event check use the event list of the last live-site build. An event published in Ticket Tailor appears in both only after the next build, at the same moment it appears on the site. Events that are still drafts in Ticket Tailor are not listed, so an editor can't prepare Greek text before the event is published.

On PR previews without events, and in `astro dev`, the field is a text box for the ID instead. A mistyped ID there is still caught by the check.

## Not yet verified in CI

- **A real Gemini failure.** The failure path was tested on PR #67 with a non-Greek source file (the status comment was re-created with the admin mention, and GitHub's notifications API listed it with reason `mention`), but never with an actual API error.
- **The `preview` job (#127) on a real CMS draft.** Check on the first draft after it merges: the Preview badge and the status comment's link should appear within a few minutes of a save, even before Cloudflare's PR comment.
- **The translation correction links (#131) on a real CMS draft.** Check on the first draft after it merges: the links appear in the status comment, a correction made through one shows in the preview, survives the next Greek save in `/admin`, and publishes with the post on Ready.
- **Cancelling a superseded run.** When an editor saves twice quickly, the older run should be cancelled. In the live test (PR #46) the bot finished before the second save, so this didn't happen.
