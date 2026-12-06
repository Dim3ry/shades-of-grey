# Minifolio: draft Google Play listing (PK1)

Draft only. Every line marked **CHECK** is one George must confirm himself before it goes in Play Console. Written in plain UK English, no em dashes, and no Games Workshop product, game or faction names anywhere in the listing text or screenshot plan.

## Sources used (checked 6 Dec 2026)
- Developer account fee and set-up: https://support.google.com/googleplay/android-developer/answer/6112435 (one-off US$25) and https://support.google.com/googleplay/android-developer/answer/13628312
- Public vs private contact details: https://support.google.com/googleplay/android-developer/answer/13634081
- Closed test rule (12 testers, 14 days): https://support.google.com/googleplay/android-developer/answer/14151465
- Data safety form: https://support.google.com/googleplay/android-developer/answer/10787469
- Content rating: https://support.google.com/googleplay/android-developer/answer/9859655
- Store listing assets: https://support.google.com/googleplay/android-developer/answer/9866151 (feature graphic is required, JPEG or 24-bit PNG with no alpha, 1024 x 500). The searches I could run did not return Google's own wording for the screenshot count and shape. Other sites say at least 2 and up to 8 phone screenshots, each side 320 to 3840 px, long side no more than twice the short side. **CHECK** these in Play Console's "Main store listing" screen, which states the live limits.

## Store details

| Field | Draft | Limit |
|---|---|---|
| App name | Minifolio | 30 characters (9 used) |
| Short description | Track your miniatures from grey plastic to battle ready. | 80 characters (56 used) |
| Category | Lifestyle (the website manifest says lifestyle and productivity; Play wants one) | **CHECK** George picks; "Productivity" is the other sensible choice |
| Type | App (not game) | |
| Tags | Hobby, Productivity, Lifestyle (Play offers a fixed list; pick the closest) | **CHECK** |
| Price | Free, no in-app purchases, no adverts | **CHECK** |
| Contact email | see the open question in pk1-george-steps.md | **CHECK** |
| Website | https://minifolio.app | |
| Privacy policy | https://minifolio.app/privacy | |

### Full description (about 1,900 of 4,000 characters)

```
Minifolio is a tracker for miniature painters. Keep every model, paint and recipe in one place, from grey plastic to battle ready.

No account. No adverts. Your collection stays on your own phone and works without internet.

MODELS
Add your units and models, give each one a stage (not started, primed, in progress, built, finished), and see your whole collection at a glance. Use a wishlist for the ones you want next. Sort and filter by game, group or progress.

PAINTING RECIPES
Write down how you painted something so you can do it again. Pick paints from the list, add steps, and ask "What can I paint now?" to see which recipes you already have the paints for. Paste in recipes from your own notes.

YOUR PALETTE
Mark each paint as owned, running low, empty or on your wishlist. See them as a list or as colour swatches. Scan a paint pot label with your camera to add it quickly.

COLOUR LAB
Try colour ideas for a scheme before you open a pot. See how colours sit next to each other and find shades that work together.

MENTOR
Ask a plain question, such as how to paint a cloak or how to base a model, and get short, friendly steps built from the app's own guides.

SHOPPING
Build a shopping list of the paints and gear you are missing. Links open the shop's own website, and Minifolio earns nothing from them.

PRIVATE BY DESIGN
Your models, photos, recipes and settings are kept on your device. Back them up and restore them whenever you like. The app counts visits in a simple, privacy-friendly way (you can switch this off in Settings). Read the full privacy page at minifolio.app/privacy.

Minifolio is an independent app made in the UK by one hobbyist. Colours are shown as approximate, so always check against the real pot.
```

**CHECK** these statements are still true on the day you submit: "Scan a paint pot label with your camera" (the label reader exists in the app, but confirm it works inside the Android app; camera permission may be asked), "Back up and restore" (check the Settings wording), and the stage names. I did not look the stage names up in the app for this draft.

The independent-app line in the description keeps the brand names out. The privacy page already carries the full trade mark notice for the Games Workshop names. **CHECK** with the solicitor (on hold) whether Play also needs a short "not affiliated" line in the description; the draft has "independent" but no names.

## Screenshot plan (6 phone screens, example data only)
Take them from the live app at https://minifolio.app on a 1080 x 1920 phone-shaped window (portrait, 9:16, inside the limits above), dark Classic theme, using only the built-in sample game data (Sample Game, Gloom Legion, Bronze Guard and so on, as in og-image.png). No real photos, no real names, no paint brand names visible.

1. Models: the unit list with stage bars.
2. Painting recipes: the recipe list ("Deep blue armour", "Orange trim").
3. Your Palette: the swatches view.
4. Colour Lab: a scheme example.
5. Mentor: one short answer to a plain question.
6. Shopping: a short shopping list.

**CHECK** before using screens 2 to 6: scan each one for any Games Workshop, Citadel, Warhammer, Tone Pro or faction name, or any paint brand name, and retake it if one shows. Screens 3 and 6 are the most likely to show paint names. If the sample paints carry brand names, crop or choose a screen without them. I have not taken these screenshots.

## Feature graphic (1024 x 500)
Made: `feature-graphic-1024x500.png`, 24-bit PNG, no transparency, about 182 KB. It is the og-image picture (Classic dark theme, three phone screens with the sample game, "Minifolio", "Track your minis, paints and recipes.", "minifolio.app") cropped and scaled to 1024 x 500. It contains no Games Workshop, Citadel, Warhammer or faction names; the only wording is the sample game's made-up names. **CHECK** you like it; the app icon on the left is the same artwork as the app icon.

## App icon
Play asks for a 512 x 512 PNG (32-bit with alpha allowed, up to 1 MB). `icon-512.png` in the app repo is 512 x 512 PNG. The artwork sits well inside the centre 80% safe zone. **CHECK** at upload time; PWABuilder will also generate the Android launcher icons.

## Data safety form: draft answers
Matches the live privacy page (last updated 1 December 2026) only. Play requires this form for every app, including ones on a closed test, and a privacy policy link. Source: https://support.google.com/googleplay/android-developer/answer/10787469

| Question | Draft answer | |
|---|---|---|
| Does the app collect or share any of the required user data types? | Yes | **CHECK** |
| Is all data encrypted in transit? | Yes (the app and its services use HTTPS) | **CHECK** |
| Can people ask for their data to be deleted? | Yes: by sending feedback; Tally replies are deleted after 12 months or sooner on request | **CHECK** |
| Account creation | None | |
| Collected: Email address | Collected, **optional**, only if the person types it in the feedback form. Purpose: App functionality (replying to the person). Not shared for adverts. | **CHECK** how Play wants "shared" answered for a service provider that stores it for you (Tally). Play says data sent to a service provider that processes it on your behalf is not "sharing". |
| Collected: Other user content (feedback messages) | Collected, optional, via the feedback form. Purpose: App functionality, Developer communications. | **CHECK** the exact data type name Play offers ("Other in-app messages" or similar) |
| Collected: App version | Sent with feedback. Purpose: App functionality. | **CHECK** whether Play wants this listed |
| Visit counts (GoatCounter) | The page says GoatCounter sees the IP address and browser type for a moment and keeps only totals (country, browser, screen size). Likely answer: approximate location (country) and App interactions (visit count), purpose Analytics, not shared. Play lets you mark data as "processed ephemerally" only when it is not stored; the totals are stored, so declare them. | **CHECK** carefully. This is the most uncertain row. |
| Hosting (Cloudflare) | Server logs of IP address and browser details to deliver and secure the site. Treat the same way as above. | **CHECK**: Play may not require declaring routine hosting logs, but declaring is safer. |
| Photos, collection, recipes, paints, settings | Not collected: they stay in the browser's storage on the device and never leave it. | |
| Shop links | Open the shop's own site; Minifolio sends no personal data. | |
| Sold or used for advertising | No | |
| Independent security review | No | |

## Content rating questionnaire: draft answers
Done in Play Console under App content, Content rating. It takes an email address (used by the rating body, not shown) and a category. Source: https://support.google.com/googleplay/android-developer/answer/9859655

| Question area | Draft answer |
|---|---|
| Category | "Utility, productivity, communication or other" (not "Game") **CHECK** |
| Violence, blood, gore | None. The app shows paint colours and model lists, no violent content. **CHECK** that no screenshot or Mentor text shows weapons or fighting; the sample game text is neutral |
| Sexual content, nudity | None |
| Language / profanity | None |
| Controlled substances (drugs, alcohol, tobacco) | None |
| Gambling or simulated gambling | None |
| User-generated content shared with other people | No. Everything stays on the person's own device. The feedback form goes to the developer only. |
| Users can interact or exchange content with each other | No |
| Shares user's location with others | No |
| Allows purchases of digital goods | No |
| Unrestricted web access | No (shop links open the shop's own site in the browser) **CHECK** how Play reads "links to the web" |
| Expected result | Lowest age rating (Everyone / PEGI 3 or similar) **CHECK** the actual result |

If you later change the app in a way that affects these answers, the questionnaire must be filled in again.
