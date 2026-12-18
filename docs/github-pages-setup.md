# Hosting the Use Case Dashboard on GitHub Pages

A step-by-step guide to get the Infrastructure Monitoring Use Case Dashboard running on GitHub Pages — free, no server required.

The published site is the **`dist/`** directory that **`make build`** / **`python3 tools/build/build.py --out dist`** produces (see [`AGENTS.md`](../AGENTS.md)). In this repository, CI builds and deploys it on every push to `main`. `dist/` is gitignored and is never committed.

---

## Prerequisites

- A GitHub account ([github.com](https://github.com))
- Git installed on your machine (`git --version` to check)
- Python 3.12+ and the repo dependencies, if you want to build locally first

---

## Step 1: Fork or Create the Repository

1. Fork this repository on GitHub, or create a new one at [github.com/new](https://github.com/new) and push a clone of this repository to it
2. Set visibility to **Public** (required for free GitHub Pages) or **Private** (requires GitHub Pro/Enterprise for Pages)

---

## Step 2: Enable GitHub Pages

1. In your repo, go to **Settings** (gear icon, top menu bar)
2. In the left sidebar, click **Pages** (under "Code and automation")
3. Under **"Build and deployment"**, set **Source** to **GitHub Actions**

Do not choose "Deploy from a branch": no branch contains the built site, because `dist/` is gitignored.

---

## Step 3: Push to `main`

Every push to `main` runs [`.github/workflows/ci.yml`](../.github/workflows/ci.yml):

1. The `build` job builds `dist/` with `--reproducible` and uploads it as the Pages artifact
2. The `deploy` job publishes that artifact with `actions/deploy-pages`

Pull requests run the same build but do not deploy. To check the site locally before pushing:

```bash
make build
# dist/ now contains index.html, api/, assets/, uc/, etc.
```

---

## Step 4: Access Your Dashboard

1. Wait for the CI run's `deploy` job to finish (a few minutes after the push)
2. Your dashboard will be live at:

```
https://YOUR_USERNAME.github.io/infra-monitoring-use-cases/
```

3. The URL also appears at the top of the **Settings → Pages** section once deployed

---

## Updating the Dashboard

Edit use case content under `content/`, commit, and push to `main`. CI rebuilds `dist/` and redeploys. There is nothing to commit from `dist/`.

---

## Optional: Custom Domain

If you want a cleaner URL like `usecases.yourdomain.com`:

1. Go to **Settings → Pages**
2. Under **Custom domain**, enter your domain
3. Add a **CNAME** record in your DNS pointing to `YOUR_USERNAME.github.io`
4. Check **"Enforce HTTPS"**

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| 404 error | Check that **Settings → Pages → Source** is **GitHub Actions**, and that the latest CI run's `deploy` job succeeded |
| Page not loading | Check Settings → Pages shows a green "Your site is live" message |
| Old version showing | Hard refresh with `Ctrl+Shift+R` (or `Cmd+Shift+R` on Mac) |
| Private repo, no Pages | GitHub Pages on private repos requires GitHub Pro or Enterprise |
