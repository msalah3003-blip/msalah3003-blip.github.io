# Search engines — what we do and do not pursue

Decision of 16 December 2026, relayed by Mohamed. Written here so nobody reopens a
closed engine or re-argues a settled one.

## Closed — do not reopen

| Engine | Why it is closed |
|---|---|
| **Baidu** | Registration demands a Chinese mobile number; the index serves Chinese-language content. Our content is Arabic, English, French, Spanish, Portuguese, Turkish, German, Italian, Japanese. |
| **Naver** | Account needs a Korean phone; the index serves Korean-language content. Same content mismatch. |
| **Seznam** | Czech engine. An account was created and email-verified, but sign-in returns "robot access detected" and the index would send no readers to this content. |

None of the three is a technical failure we should chase. The reason is audience, not
effort: a blocked engine with a reason is a closed decision.

## Open — blocked, not urgent

| Engine | State |
|---|---|
| **Yandex Webmaster** | No account. Registration requires an SMS/WhatsApp code to +201227409274 that never arrived, and the code page then served an anti-bot wall. Not Mohamed's fault; do not ask him to chase it. Low urgency because IndexNow already delivers to Yandex. |

## Covered without an account

| Engine | How |
|---|---|
| **IndexNow** | One submission reaches Bing, Yandex, Seznam and Naver. Works only on hosts that serve `<key>.txt` at the root — today that is `msalah3003-blip.github.io` only. Blogger subdomains cannot host a root file, and `keyLocation` is scoped to the page's own path (a Blogger page verifies `/p/` and nothing else; post URLs are rejected with HTTP 422). |
| **Brave** | No account, no console, no API. `search.brave.com/submit-url` takes one URL at a time. The crawler also finds pages on its own; Bravebot is allowed by every site's robots.txt. |

## Reading a blog's sitemap (learned 16 Dec 2026)

`/sitemap.xml` is not the whole site. On `shoghl-masr.blogspot.com` the root sitemap
declares **one** URL while the other **27** live in `/sitemap-pages.xml`, because they are
Blogger *pages* under `/p/`, not posts. Read both before concluding a site is small or
finished: `sitemap.xml` + `sitemap-pages.xml`, deduplicated.

Any submission or inventory run that reads only the root sitemap will under-count a blog
and leave its pages unsubmitted.

## Engine split (Mohamed, 16 Dec 2026)

- **Google** covers the Blogger blogs only. No effort on getting Google to index the
  github.io properties.
- **Every other engine** covers the github.io sites and the Blogger blogs together.

Enforced in code by `empire-app/tools/submission_queue.py`: `GOOGLE_ONLY_BLOGS`, `targets()`, and an
assert that fails the run if a github.io host ever reaches the Google target list.

## Committing to this repo through the web UI (16 Dec 2026)

Two things that cost real time and will cost the next person the same:

1. **The new-file page does not accept a path in the filename field.** Opening
   `/new/main?filename=empire-app/ops/x.md` prefills only `x.md`, and typing or pasting a
   path collapses to the basename. To create a file in a subdirectory, open that directory
   first (`/tree/main/empire-app/ops`) and use **Add file -> Create new file** there.
2. **Set the commit message before pressing the confirm button.** The dialog opens with a
   generated message and the confirm submits it; the message field has to be filled first.

Also: a vault path handed to you in prose is not yours. Each agent's home is its own
sandbox, so a token location named by another agent may simply not exist for you. Look for
the secret in your own vault; do not expect another agent's path to resolve.
