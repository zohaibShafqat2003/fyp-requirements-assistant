# Apnaa Addaa Sydney — Website & Marketing Package

Companion strategy document for the website built in this folder (`index.html`, `menu.html`, `about.html`, `contact.html`). Everything here is a **draft for the business owner to review, correct, and approve** before anything goes live.

---

## 1. Homepage Wireframe (section by section)

1. **Header** — logo, nav (Home / Menu / About / Visit Us / Contact), "Order Online" button, hamburger menu on mobile
2. **Hero** — headline, subheading, 3 CTAs (Order Online, Get Directions, View Menu), food photo placeholder
3. **Trust bar** — Pure Vegetarian · Indian Street Food · Pendle Hill · Takeaway & Delivery
4. **About** — brand story + "what is an addaa" callout, link to full About page
5. **Featured menu** — 8 signature items in cards, categorised, link to full Menu page
6. **Online ordering** — Square ordering link, Uber Eats placeholder, call-to-order
7. **Visit us** — address, embedded Google Map, directions/call buttons
8. **Opening hours** — placeholder table, clearly marked "to confirm"
9. **Instagram** — feed placeholder grid + follow CTA
10. **Reviews / social proof** — general trust language + placeholder public comments (marked for verification)
11. **Contact (brief)** — CTA recap, links through to the full contact form
12. **Footer** — brand, sitemap links, contact links
13. **Sticky mobile bottom bar** — Call · Directions · Order (all breakpoints under 900px)

Full copy for every section lives directly in `index.html`; `menu.html`, `about.html`, and `contact.html` carry the dedicated pages.

---

## 2. Design Direction

- **Feel**: warm, street-food energy, community-first — not a corporate restaurant chain
- **Layout**: mobile-first, rounded cards (16–24px radius), generous whitespace, bold chunky headings
- **Imagery**: large, appetising food photography; every image slot in the build is a clearly labelled placeholder until real photos are supplied
- **Motion**: minimal — subtle hover/press states on buttons only, no gimmicks

### Colour Palette

| Role | Colour | Hex |
|---|---|---|
| Primary / CTA | Deep red | `#B3261E` |
| Secondary / accent | Saffron orange | `#F4A100` |
| Background | Warm cream | `#FFF7EC` |
| Background alt | Soft cream-gold | `#FDECD2` |
| Text / dark sections | Charcoal | `#241C1A` |
| Accent (veg tag, highlights) | Green | `#3F7D4F` |

### Fonts

- **Headings**: [Baloo 2](https://fonts.google.com/specimen/Baloo+2) — rounded, friendly, street-signage energy
- **Body**: [Nunito Sans](https://fonts.google.com/specimen/Nunito+Sans) — clean and highly legible on mobile
- Both are free Google Fonts, already wired into every page via `<link>` tags

---

## 3. CTA Strategy

Repeated throughout every page and in the sticky mobile bar:

- **Order Online** → links to `https://apnaa-addaa-sydney.square.site/`
- **Get Directions** → links to the client-supplied Google Maps share link
- **Call Now** → `tel:+61423745498`
- **Follow on Instagram** → `https://www.instagram.com/apnaa_addaa_sydney`
- **View Menu** → `menu.html`

Mobile sticky bar (Call / Directions / Order) stays visible on every page under 900px width so the top 3 conversion actions are always one tap away.

---

## 4. SEO

**Title tag** (54 chars):
`Indian Street Food Pendle Hill | Apnaa Addaa Sydney`

**Meta description** (155 chars):
`Pure vegetarian Indian & Gujarati street food in Pendle Hill. Vada Pav, Methi Gota, Sev Usal & Masala Chai. Order online or visit us today.`

**H1**: `Pure Vegetarian Indian Street Food in Pendle Hill`

**H2 structure (homepage)**:
- Your Local Addaa for Chai, Snacks & Street Food
- Featured Menu
- Craving Apnaa Addaa at Home?
- Visit Us in Pendle Hill
- When to Find Us
- Follow the Flavour on Instagram
- Loved by Locals
- Hungry Now?

**Target keywords used across copy**: Indian street food Pendle Hill, vegetarian Indian food Pendle Hill, Gujarati food Sydney, Vada Pav Sydney, Methi Gota Sydney, Sev Usal Sydney, Masala Chai Pendle Hill, Indian takeaway Pendle Hill, vegetarian takeaway Sydney — plus suburb mentions (Wentworthville, Toongabbie, Parramatta, Seven Hills, Blacktown, Western Sydney) in the footer and location copy.

**Schema markup**: `Restaurant` JSON-LD is embedded in `index.html` `<head>` (name, address, phone, cuisine, vegetarian flag, social links, menu URL). The `openingHoursSpecification` block is intentionally a placeholder and **must be replaced with real hours** before launch — do not deploy with fake hours live in schema.

---

## 5. Google Business Profile Description (draft, ≤750 chars)

> Apnaa Addaa Sydney is a pure vegetarian Indian street food spot in Pendle Hill, serving Gujarati snack favourites like Methi Gota, Sev Usal, and Gathiya alongside classics like Vada Pav, Dabeli, Samosa Chaat, Bhel Puri, and Pav Bhaji — plus hot Masala Chai. "Addaa" means a place where people gather and feel at home, and that's the vibe we've built here: quick, affordable, comforting vegetarian street food for takeaway, snacking, and chai catch-ups. Located near Pendle Hill station, easy for locals across Wentworthville, Toongabbie, and Parramatta. Order online, call ahead, or drop by — we love what we do.

*(Confirm final wording, category selection, and photos with the owner before publishing to Google.)*

---

## 6. Instagram Bio Rewrite

Current tone reference: "WE LOVE WHAT WE DO"

Suggested bio:
```
Apnaa Addaa Sydney 🫖
Pure Vegetarian Indian Street Food 🌱
📍 Pendle Hill NSW | Vada Pav · Methi Gota · Chai
We love what we do ❤️
👇 Order online / find us
[link to https://apnaa-addaa-sydney.square.site/ or a Linktree]
```

---

## 7. Ten Instagram Content Ideas

1. Behind-the-counter reel: making Vada Pav from potato mash to final chutney drizzle
2. "Chai break" series — pouring masala chai in slow motion with steam, captioned with a local saying
3. Customer POV: "first bite" reaction reel eating Sev Usal
4. Weekly "Addaa Special" post — one dish highlighted with a short origin story (e.g. why Gujaratis love methi gota)
5. Carousel: "Full Menu Tour" — one slide per category with a one-line description
6. Staff/owner intro reel — the people behind the counter, casual and personal
7. "Spot the addaa" — a photo/video showing the shopfront and street context near Pendle Hill station for local recognition
8. UGC repost day — reshare customer stories/tags with a thank-you caption
9. Quick comparison post: "Vada Pav vs Dabeli — which one's your addaa order?" (poll sticker)
10. Festival/seasonal specials teaser (Diwali, Navratri, monsoon chai weather) tied to a limited-time item

---

## 8. Five Meta Ad Angles (local promotion)

1. **Local discovery** — "Craving real Gujarati street food in Western Sydney? Apnaa Addaa Sydney is 5 minutes from Pendle Hill station." (Geo-targeted radius ad, Pendle Hill/Wentworthville/Toongabbie/Parramatta)
2. **Nostalgia/comfort angle** — "Miss the taste of home? Vada Pav, Methi Gota & Masala Chai, made fresh daily." Targeting South Asian community interest groups.
3. **Order-online push** — "Skip the queue. Order your Apnaa Addaa favourites online for pickup." Direct link to the Square ordering page, conversion-optimised campaign.
4. **Family/casual bite** — "Quick, affordable, vegetarian, and kid-friendly — your new go-to takeaway stop in Pendle Hill." Targeting local families.
5. **Student/commuter angle** — "Grab a hot chai and a snack on your way home from the station." Targeted radius ad around Pendle Hill station at peak commute hours.

*(All angles avoid unverified claims — no "best in Sydney," no fake awards, no certification claims not confirmed by the owner.)*

---

## 9. Website Developer Brief

**Objective**: Give Apnaa Addaa Sydney a professional, mobile-first web presence that converts local traffic into orders, visits, calls, and Instagram follows, and improves local SEO/trust versus relying on Instagram + Google Maps alone.

**Current build** (this folder):
- Plain HTML/CSS/JS, no build step, no dependencies — open `index.html` directly or serve statically
- 4 pages: Home (`index.html`), Menu (`menu.html`), About (`about.html`), Contact/Visit (`contact.html`)
- Shared styles in `assets/css/styles.css`, shared behaviour in `assets/js/script.js`
- Mobile sticky bottom bar (Call / Directions / Order) on all pages
- Google Maps embedded via a query-based iframe (no API key required); swap for the exact Place ID once confirmed
- Contact form is client-side only (`preventDefault` + a status message) — **must be wired to a real backend** (email, form service, or CRM) before launch
- Restaurant/LocalBusiness JSON-LD schema present on the homepage; opening hours in it are placeholders

**Outstanding before launch**:
- Replace every "📸 placeholder photo" block with real, compressed food/storefront photography (WebP recommended)
- Wire the contact form to a real endpoint (e.g. Formspree, a serverless function, or the owner's CRM/email)
- Confirm and hard-code real opening hours (visible copy **and** the JSON-LD schema)
- Confirm and finalise menu prices, replacing every "Price TBC" placeholder
- Confirm the Uber Eats link (or remove the button if not applicable)
- Register a domain and set up hosting (e.g. Netlify/Vercel/Cloudflare Pages for a static site of this size); update `canonical`/`og:url` tags to match the real domain
- Add real Instagram feed embed (in place of the placeholder grid) once an embed method is chosen (native embed vs. third-party widget)
- Run a Lighthouse/PageSpeed pass and compress images before go-live
- Add favicon/app icons and a real Open Graph cover image
- Submit sitemap to Google Search Console once domain is live

**Tech notes**: no framework dependency by design — keeps hosting cheap and maintenance trivial for a small local business. If the owner later wants a CMS for self-service menu/price edits, a lightweight option (e.g. a headless CMS or a simple JSON-driven menu) can be layered in without a full rebuild.

---

## 10. Checklist — Confirm With Business Owner Before Publishing

- [ ] Exact opening hours for every day of the week
- [ ] Current menu and final prices
- [ ] Whether they operate as a food truck, a shop, or both
- [ ] Whether they offer catering or bulk orders
- [ ] Whether any seating is available on-site
- [ ] Whether they want WhatsApp ordering added as a channel
- [ ] Whether they have a logo file (vs. the text-based placeholder logo used here)
- [ ] Whether they have professional food photography, or need it commissioned
- [ ] Whether an Uber Eats (or other delivery platform) link should be added, and the live URL
- [ ] Whether they want a booking system, or ordering/directions only is sufficient
- [ ] Whether they have official brand colours (vs. the palette proposed here)
- [ ] Whether +61 423 745 498 is the correct, current phone number
- [ ] Whether any halal-related wording should be included or explicitly avoided
- [ ] Whether "pure vegetarian" is accurate and should remain the official positioning
- [ ] Final domain name / hosting preference
- [ ] Sign-off on the public review quotes used in the Reviews section (or remove until verified)

---

*This package is a draft built from publicly available information (Instagram profile, Google Maps listing, existing Square ordering page). Nothing here — hours, prices, certifications, or claims — should be treated as final until confirmed by the business owner.*
