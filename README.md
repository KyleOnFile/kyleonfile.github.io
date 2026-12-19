# kyleonfile.com

A self-hosted rebuild of the portfolio that used to live on Adobe Portfolio.
Same pages, same addresses, same layout. Built with [Astro](https://astro.build), which
turns the files here into plain HTML, CSS and images that any static host can serve.

## Run it on your computer

You need a current [Node.js](https://nodejs.org) (version 22.23 or newer; `node -v` shows yours). In Terminal:

```
cd ~/Documents/kyleonfile/site
npm install        # first time only
npm run dev
```

Then open http://localhost:4321. Changes you save show up straight away.

`npm run build` writes the finished site to `dist/`. That folder is what gets hosted.

## Where things are

| What | Where |
| --- | --- |
| Name, menu, email, LinkedIn | `src/data/site.json` |
| Project list on the home page (order, titles, blurbs) | `src/data/gallery.json` |
| Each page's content, top to bottom | `src/data/pages/<page>.json` |
| Images (several sizes of each) | `public/images/` |
| Colours, type, spacing | `src/styles/site.css` |
| Header, footer, mobile menu | `src/layouts/Base.astro` |
| How images, text, buttons, grids and columns are drawn | `src/components/` |

A page is a list of "modules": `image`, `text`, `button`, `grid`, `columns`, `embed`.
To add a page, add a file to `src/data/pages/`; it is built at `/<slug>`.
To add it to the home page, add an entry to `gallery.json`.

## Adding or replacing an image

1. Put the full-size file in `../capture/images/sized/` named `<id>_rw_<width>.png`
   (any id in the same 8-4-4-4-12 pattern as the others, or reuse one to replace it).
2. Run `python3 tools/optimize_images.py` (needs `pip install pillow`).
   It makes the web sizes and updates `src/data/images.json`.
3. Refer to it by its id in a page file.

## What differs from the Adobe version

- **Typeface.** The old site used Futura PT through Adobe Fonts, which can't be
  self-hosted without a licence. This uses Jost (open source), sized to match.
  To change it, see the top of `src/styles/site.css`.
- **Contact form.** There is no server behind a static site. Until
  `contactFormEndpoint` is set in `src/data/site.json` (Formspree, Netlify Forms
  and similar give you one), the button opens the visitor's email app with the
  message filled in.
- **Images** are WebP at 600 / 1200 / 1920 / 3840 px wide, made from the largest
  version Adobe served. The untouched originals are in `../capture/images/original/`.
- **Icons** (LinkedIn, email, back-to-top arrow) were redrawn.

## Publishing

The site is set up for GitHub Pages. Every push to the `main` branch runs
`.github/workflows/deploy.yml`, which builds the site and publishes it.
One-time setup on github.com: Settings > Pages > Source: "GitHub Actions".

## The capture folder

`../capture/` is the archive of the old site: every page's HTML, its stylesheets,
and all images. It isn't part of the website and shouldn't be uploaded with it.
`tools/extract_content.py` is the script that turned those pages into the files in
`src/data`; you only need it again if the old site is re-captured.
