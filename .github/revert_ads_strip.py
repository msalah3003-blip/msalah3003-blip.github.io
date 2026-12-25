import subprocess, sys, os

STRIP = "5889dcc5a5"

def run(cmd, check=True):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if check and p.returncode != 0:
        print("CMD FAILED:", cmd)
        print(p.stdout[-3000:])
        print(p.stderr[-3000:])
        sys.exit(1)
    return p.stdout.strip()

head0 = run("git rev-parse HEAD")
print("HEAD before:", head0)

# 1) revert the strip commit, no commit yet
run(f"git revert --no-commit {STRIP}", check=False)

# 2) resolve conflicts: the side that carries an ad tag wins
conf = run("git diff --name-only --diff-filter=U", check=False).split()
print("conflicts:", len(conf))
for f in conf:
    theirs = subprocess.run(f'git show :3:"{f}"', shell=True, capture_output=True, text=True).stdout
    ours = subprocess.run(f'git show :2:"{f}"', shell=True, capture_output=True, text=True).stdout
    def has_ad(s):
        return ("atOptions" in s) or ("dataset.zone" in s) or ("adsense" in s.lower()) or ("monetag" in s.lower())
    if has_ad(theirs) and not has_ad(ours):
        run(f'git checkout --theirs -- "{f}"')
        print("kept reverted (has ad tag):", f)
    elif has_ad(ours):
        run(f'git checkout --ours -- "{f}"')
        print("kept current (has ad tag):", f)
    else:
        run(f'git checkout --theirs -- "{f}"')
        print("neither has ad tag, took reverted:", f)
    run(f'git add -- "{f}"')

# 3) al-aqeedah and .github stay exactly as they are now
run(f'git checkout {head0} -- al-aqeedah .github')
run("git add -A")

changed = run("git diff --cached --name-only", check=False).split()
print("files staged:", len(changed))
if not changed:
    print("nothing to commit")
    sys.exit(0)

run('git config user.name "Instinct agent"')
run('git config user.email "agent@instinct.local"')
run('git commit -m "revert 5889dcc: restore third-party ad code across sites (main decision 2026-12-25)"')

for attempt in range(3):
    p = subprocess.run("git push origin HEAD:main", shell=True, capture_output=True, text=True)
    if p.returncode == 0:
        print("pushed on attempt", attempt + 1)
        break
    print("push attempt", attempt + 1, "failed:", p.stderr[-800:])
    run("git pull --rebase origin main", check=False)
else:
    print("push failed after 3 attempts")
    sys.exit(1)

# report how many staged files carry an ad tag
ad = 0
for f in changed:
    try:
        s = open(f, encoding="utf-8", errors="ignore").read()
    except Exception:
        continue
    if ("atOptions" in s) or ("dataset.zone" in s):
        ad += 1
print("staged files with an ad tag:", ad, "of", len(changed))
