# cherokee-project.com

Source of the Cherokee project website. Built with Astro and deployed to
GitHub Pages by GitHub Actions.

## Requirements

- Node.js 22 or newer
- Python 3.12 or newer
- A checkout of `cherokee/webserver` for the manual sources

## Local development

Point `CHEROKEE_WEBSERVER` at the webserver checkout (defaults to `../webserver`):

    export CHEROKEE_WEBSERVER=../webserver
    npm ci
    npm run dev

`npm run dev` renders the manual from the webserver repository before
starting the Astro dev server at <http://localhost:4321/>.

`npm run build` renders the manual, builds the static site into `dist/`, and
builds the Pagefind search index. `npm run preview` serves the result.

## Documentation

The manual is not stored in this repository. `scripts/render_docs.py` reads
`doc/*.txt` from the webserver checkout with its vendored AsciiDoc, writes
HTML fragments and a manifest into `src/generated/docs/`, copies
`doc/media/images` into `public/doc/`, and writes redirect stubs for retired
page names plus `public/sitemap.xml`.

Navigation sections are defined in `scripts/doc_nav.json`. Update it when
pages are added to or removed from the manual. The build fails if a listed
page is missing.

## Checks

    npm run build
    python3 scripts/check_site.py

`scripts/check_site.py` verifies internal links, anchors, assets, required
outputs, redirect stubs and sitemap targets in `dist/`. Add `--external` to
also probe external URLs (informational; failures do not fail the run).

## Deployment

`.github/workflows/deploy.yml` runs on pushes to `master`, a daily schedule,
manual dispatch, and optionally `repository_dispatch` with type
`docs-updated` (for example from a webserver workflow that fires when `doc/`
changes). It checks out both repositories, validates the manual sources,
builds the site, checks it, and deploys the artifact through GitHub Pages.

The Pages source must be set to "GitHub Actions" in the repository settings.
The `cherokee-project.com` custom domain stays configured there.

## Layout

- `src/pages/`: Home, Download, Contribute, License, 404 and the `/doc/` routes
- `src/layouts/`: `BaseLayout.astro` (site shell) and `DocLayout.astro` (manual shell)
- `src/components/`: manual landing page and shared pieces
- `src/styles/global.css`: Tailwind CSS v4 import, theme tokens and manual styles
- `scripts/`: manual renderer, commits fetcher, AsciiDoc config, navigation map, site checker
- `public/`: static assets, contribution agreement files, `robots.txt`, `CNAME`
- `dist/`: build output (generated)
