# VietFetch project page

Open `index.html` in a checkout to preview the Vietnamese page. Append `#en` for English. The page needs no API key, tracking script, CDN or build service.

Run `python3 site/export.py DIRECTORY` from the repository root to prepare a new, empty destination for a static host. Only the HTML, VietFetch logo, favicon and three screenshots are exported. Do not publish the entire repository as the site.

To exercise the exported files with a locally installed Playwright and Chromium, run `node site/test.cjs DIRECTORY` in your development environment. It checks both languages, image loading, guide destinations and horizontal fit at five widths. No clicks leave the local preview.
