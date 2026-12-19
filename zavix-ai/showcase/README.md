# Zavix AI — expo showcase website

A premium 3D site that promotes, explains, demonstrates and proves the eight-agent pipeline, on **synthetic data
only**. Sections: Overview (hero, one-liner, team/booth, Try It, recorded walkthrough), How it works (tasks, workflow,
tools and data, human approval points), Live demo (input → real agent steps → output, with a human-approval stop),
Trust (measured tests, accuracy, speed, cost, mistakes, limits, safety, disclaimer), Team (members, links, QR code),
Login and Sign-up (Supabase Auth; the live sandbox needs a signed-in user, checked by the server).

## Run it on this computer

```powershell
.\.venv\Scripts\python showcase\serve.py --dev
```
Open http://127.0.0.1:8770 (`--dev` skips login; without it, set `SUPABASE_URL` and `SUPABASE_ANON_KEY` first).

## Before the expo: fill in your details

Edit `showcase/public/js/site-config.js`: team name, booth number, member names and roles, contact email, slides link.
Re-measure the Trust numbers after any change to the agents:
```powershell
.\.venv\Scripts\python showcase\build_data.py
```

## Put it online (Vercel + Supabase) - your steps

1. **Supabase** (free): create a project at supabase.com → *Project Settings → API*: copy the **Project URL** and the
   **anon public** key. Under *Authentication → Providers*, Email is on by default. For an expo you may turn off
   "Confirm email" so visitors can sign up and use the demo at once.
2. **GitHub**: the showcase must be pushed (ask Claude to upload it).
3. **Vercel** (free Hobby plan): *Add New → Project* → import the GitHub repository → set **Root Directory** to
   `zavix-ai` → Framework preset **Other** → add Environment Variables `SUPABASE_URL` and `SUPABASE_ANON_KEY` → Deploy.
4. Put the Vercel address (e.g. `https://zavix-ai.vercel.app`) into `siteUrl` in `site-config.js`, then make the QR code
   point to it and upload again:
   ```powershell
   .\.venv\Scripts\python showcase\make_qr.py https://YOUR-SITE.vercel.app
   ```
5. In Supabase → *Authentication → URL Configuration*, set the Site URL to the same address.

**Never** put the Supabase *service_role* key anywhere in this project - only the public anon key is used.

## How it is built

- `showcase/public/` - static site: `index.html`, `css/site.css`, `js/app.js` (pages), `js/scene.js` (Three.js 3D
  pipeline), `js/site-config.js` (your details), `vendor/` (Three.js and supabase-js, MIT, copied locally - nothing loads
  from outside), `data/` (recorded run and measured metrics, synthetic).
- `api/run.py`, `api/config.py` - Vercel Python functions; logic in `src/zavix/showcase/` (`run.py` runs the real
  pipeline with a step reporter; `service.py` checks the login with Supabase and the input limits).
- `vercel.json` - output folder, bundled files, security headers (CSP: only this site and `*.supabase.co`).
- Every live run uses a fresh temporary folder with fictional data; visitor inputs are limited to fixed choices.
