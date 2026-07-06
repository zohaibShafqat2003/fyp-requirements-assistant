# Apnaa Addaa Sydney — Website

Static, dependency-free website concept for **Apnaa Addaa Sydney**, a pure vegetarian Indian & Gujarati street food spot in Pendle Hill, NSW.

## Live preview

Deployed via GitHub Pages (see `.github/workflows/deploy-apnaa-addaa-pages.yml`):
**https://zohaibshafqat2003.github.io/AIMARES-AI-Assisted-Multi-Agent-Requirements-Engineering-System/**

If that link 404s, GitHub Pages likely still needs its one-time source toggle — see the repo's Settings → Pages, set "Build and deployment → Source" to **GitHub Actions**, then re-run the workflow.

## Preview locally

No build step required. From this folder:

```bash
python3 -m http.server 8080
# then open http://localhost:8080/
```

Or just open `index.html` directly in a browser.

## Structure

```
index.html      Home page (full one-pager: hero, menu highlights, about, order, visit, hours, instagram, reviews, contact)
menu.html       Full categorised menu
about.html      Brand story / "what is an addaa"
contact.html    Map, hours, enquiry form
assets/css/     Shared stylesheet
assets/js/      Shared behaviour (mobile nav toggle, contact form placeholder handler)
DELIVERABLES.md Strategy package: SEO, GBP description, Instagram bio + content ideas, ad angles,
                developer brief, and the pre-launch confirmation checklist
```

See `DELIVERABLES.md` for everything that still needs sign-off from the business owner (hours, prices, photos, Uber Eats link, etc.) before this goes live.
