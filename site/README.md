# site/ — the project landing page

A single-file static site (`index.html`) that publishes to GitHub Pages.
It lives **in a folder on the main branch** — not on an orphan `gh-pages`
branch — so you edit it alongside the code and review it in the same PRs.

## Files

- `index.html` — the whole site: embedded CSS design system + inline SVG.
  Edit the copy; keep the `<style>` block so every Jenkins Robotics
  project looks consistent. Search for `PROJECT` and `your-org/your-repo`
  to fill in the placeholders.
- `.nojekyll` — tells GitHub Pages to serve the files as-is (no Jekyll
  build step).
- `README.md` — this file.

## How it deploys

A GitHub Actions workflow (`.github/workflows/pages.yml`) uploads this
folder and deploys it to Pages on every push to `master` that touches
`site/`. Branch-based "Deploy from a branch" only serves `/` or `/docs`,
so an arbitrarily-named folder like `site/` is published via Actions —
the modern, GitHub-recommended path.

**One-time repo setting:** Settings → Pages → Build and deployment →
Source → **GitHub Actions**. After that, pushes deploy automatically;
the live URL shows up in the workflow run summary.

## Editing

Edit `index.html` directly, commit to `master`, push. The Pages build is
automatic. Preview locally by opening the file in a browser, or:

```bash
python3 -m http.server -d site 8000   # then visit http://localhost:8000
```
