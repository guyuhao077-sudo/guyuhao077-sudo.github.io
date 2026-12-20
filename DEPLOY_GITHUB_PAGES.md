# Deploy `https://guyuhao077-sudo.github.io` (3 Simple Steps)

This directory is a **privacy-audited, pure static** export ready for GitHub Pages.

## Step 1: Preview locally first (recommended)
```bash
bash ./local_preview.sh
```
Open `http://127.0.0.1:8810/` and verify every exhibit looks great in dark/light mode.

## Step 2: Create the public GitHub Pages repository & push
```bash
git init -b main
git add .
git commit -m "Initial public launch: Quant Research & Interactive AI Lab"
gh repo create guyuhao077-sudo.github.io --public --source=. --remote=origin --push
```
*(Or create an empty public repo named `guyuhao077-sudo.github.io` on github.com and run `git remote add origin https://github.com/guyuhao077-sudo/guyuhao077-sudo.github.io.git && git push -u origin main`.)*

## Step 3: Visit your live site (~60 seconds after push)
- **Live URL**: `https://guyuhao077-sudo.github.io/`
- `.nojekyll` is already included so all HTML/CSS/MP4/PNG assets serve directly.
- Every future update can be rebuilt safely by running `python3 build_github_pages.py` from the Studio directory (which preserves `.git/` and re-runs the fail-closed privacy audit).
