# NRAA SSR – WPFG 2027 Event Issue (limited distribution)

**Private repository.** The NRAA Standard Shooting Rules issued for the 2027 World Police & Fire Games
(WARA Shooting Complex, Pinjar): Chapters 2, 16, 17 and 18, under the NRAA authorisation of
8 December 2026. Not for broader NRAA implementation; do not make this repository public, fork it
publicly or republish its content.

These chapters are kept apart from the public SSR library (james-nraa/SSR) until they are adopted for
all states. Adoption = a pull request to the SSR library moving them in, after the post-event feedback
(authorisation, condition 7).

## What's here

```
docs/source/           the documents as issued (event rules PDF, authorisation letter) - never edited
docs/ssr/              the rules, one page per chapter, every rule linkable (#16.5.11)
docs/authorisation.md  the authorisation and its conditions
data/ssr-in-force.json index of the SSR in force (V2.1), so references outside the event issue link to it
tools/import_event.py  imported docs/ssr from the PDF (first commit = the text as issued)
```

## Reading it

- **PDF and offline site:** each release attaches `SSR-WPFG2027.pdf` and `SSR-WPFG2027-site.zip`.
  Unzip the site and open `index.html`: it works from a laptop with no connection.
- On GitHub: browse `docs/ssr/` (rule links work in the built site, not on GitHub).

Only people with access to this repository can read these. Give WARA officials access as collaborators
(Settings → Collaborators), read only.

## Changing the rules

The first commit holds the text exactly as issued. Every change after it is a pull request, so the
difference from the Board-authorised text is always visible (`git diff as-issued`).
