"""Single source of the publishing identity for every line that commits to GitHub.

Read it, do not copy it: PUBLISHER_NAME / PUBLISHER_EMAIL below come from the shared file
empire-app/tools/publisher-identity.json in msalah3003-blip/msalah3003-blip.github.io.
The literals are only a fallback for when the file cannot be fetched, and they must stay
identical to it. No script may commit with another name or email, and nothing may be uploaded
through the GitHub web UI: that stamps the account owner's personal email on the commit.
"""
import json
import urllib.request

IDENTITY_URL = ("https://raw.githubusercontent.com/msalah3003-blip/msalah3003-blip.github.io"
                "/main/empire-app/tools/publisher-identity.json")
FALLBACK = {"name": "one-world publisher", "email": "publisher@users.noreply.github.com"}


def identity():
    """Return (name, email) for git author and committer. Never raises."""
    try:
        with urllib.request.urlopen(IDENTITY_URL, timeout=15) as r:
            d = json.loads(r.read().decode("utf-8"))
        if d.get("name") and d.get("email"):
            return d["name"], d["email"]
    except Exception:
        pass
    return FALLBACK["name"], FALLBACK["email"]


PUBLISHER_NAME, PUBLISHER_EMAIL = identity()


def git_author():
    return {"name": PUBLISHER_NAME, "email": PUBLISHER_EMAIL}


if __name__ == "__main__":
    print(PUBLISHER_NAME, "<%s>" % PUBLISHER_EMAIL)
