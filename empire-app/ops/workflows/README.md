# adsense-head.fixed.yml

The live workflow is `.github/workflows/adsense-head.yml`. Changing a file under
`.github/workflows/` needs a token with the `workflow` scope, and the publishing
token does not have it (403 `Resource not accessible by personal access token`,
also on the Actions disable endpoint). So the corrected version waits here.

What it changes:

- `SKIP_PATHS`: the two portfolio case studies (noindex drafts, not linked), plus
  the fragment and scratch paths that are not pages.
- Skips every page whose head carries a `noindex` robots meta.
- The commit step rebases and retries up to five times. The old bare `git push`
  lost the race with other publishers four times on 11 Dec
  (`! [rejected] main -> main (fetch first)`).

To apply: copy it over `.github/workflows/adsense-head.yml` from an account that
can write workflows, or re-run the same edit with a `workflow`-scoped token.
