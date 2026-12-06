# PK1: George's steps to get Minifolio on Google Play

Plain words, in order. Nothing here needs coding knowledge. Lines marked **CHECK** are rules I could only confirm from search results or secondary sites, so look at the official page named next to them before you act. Researched 6 Dec 2026.

## OPEN QUESTION FOR YOU FIRST: the public contact email

Google Play wants a contact email shown on the app's page. Minifolio's privacy page currently gives the feedback form as the only way to contact you. You need to choose one of these before you create the developer account:

1. **A dedicated email address just for Minifolio** (for example a new free address made only for this). **Recommended.** Strangers can see it, so spam goes there and not to your own inbox, and your name stays out of it. Play also uses a contact email to reach you about problems, so choose one you will actually check.
2. **Your own email.** Quicker, but it will be public and attached to the app.

Also tell me which you pick, because the privacy page should then name that route (see "Privacy page wording" at the bottom).

Official page on what is shown publicly: https://support.google.com/googleplay/android-developer/answer/13634081

## Step 1. Create the Google Play developer account (one-off US$25)

1. Go to https://play.google.com/console/signup with a Google account you are happy to keep for this. (Source for the fee: https://support.google.com/googleplay/android-developer/answer/6112435)
2. Choose **Personal** (you are one person, not a company).
3. It will ask for, as far as I can find: your legal name, address, a contact email, a contact phone number (verified by a text code), and a payment card in your own name for the $25. It may ask for a photo ID. Prepaid cards are not accepted. (Source: https://support.google.com/googleplay/android-developer/answer/13628312)
4. **Before you type your home address, email or phone number, read this.** Google keeps two sets of contact details: private ones for Google only, and public ones shown on your app's page. Google's page says the developer email is shown, and one article says a personal account shows legal name, country and email but not the private phone number, while another page lists the phone number as shown. These disagree. **CHECK**: after sign-up, open Play Console, Manage account, Account details, Play developer profile, which shows exactly what is public. If the phone number or address would be shown and you do not want that, stop and ask me before going further. Google also says traders (people selling things) have their contact details shown more widely from 2027. Minifolio is free with no sales, so you may count as not a trader. **CHECK** the "trader" question honestly when Play asks it.
5. Use the dedicated email from the question above for the **public** email.
6. Verification can take a few days. Keep going with step 2 meanwhile.

## Step 2. Make the Android file with PWABuilder (on your PC)

1. Go to https://www.pwabuilder.com and type `https://minifolio.app`. Press Start. Wait for the report. After my pull request is merged and deployed, the manifest checks should be green.
2. Choose **Package for stores**, then **Android**.
3. Set the **Package ID** to exactly `app.minifolio`. This cannot be changed after you publish.
4. Leave "Signing key" on **Create new** so PWABuilder makes one. Write down the key password, store password and key alias it shows you.
5. Download the zip. Inside are the app file (`.aab`) and the **keystore** (a file ending `.keystore` or `.jks`) plus a text file of passwords.
6. **Keep the keystore and the passwords safe, in two places** (for example a password manager and an encrypted USB stick). **Never put them in GitHub or in any project folder.** If you lose them you cannot update the app. Never paste them into a chat with me either.

## Step 3. Upload to a closed test, turn on Play App Signing, then link the website

1. In Play Console press **Create app**. Name `Minifolio`, English (UK), App, Free. Accept the declarations.
2. Fill in the **App content** items (privacy policy `https://minifolio.app/privacy`, Data safety, Content rating, target audience, ads: none). Draft answers are in `store-listing.md`. Check each yourself.
3. Fill in the main store listing from `store-listing.md` and add the screenshots and feature graphic.
4. Go to **Testing, Closed testing**, create a track, and upload the `.aab` file. Let Play turn on **Play App Signing** (it is on by default for new apps; accept it).
5. After the upload, open **Test and release, App integrity** (Play Console's wording may differ slightly). Find the **App signing key certificate** and copy its **SHA-256 certificate fingerprint**. It is long, with pairs of letters and numbers separated by colons.
6. Tell me, in Claude Code on the app repo, something like: *"Replace REPLACE_WITH_PLAY_APP_SIGNING_SHA256 in .well-known/assetlinks.json with this fingerprint: <paste>"*. It is a one-line change. Merge it and deploy. Then open `https://minifolio.app/.well-known/assetlinks.json` in a browser to check it shows the fingerprint and not the placeholder. Without this the app opens with a browser address bar across the top instead of full screen.
7. Do not use the upload key's fingerprint from PWABuilder for this. Use the **app signing** one from Play (some people add both; ask me if unsure).

## Step 4. Recruit testers (the closed test rule)

The rule: a new personal account must have **at least 12 testers opted in to the closed test, continuously for 14 days**, before it can ask for production access. Official page: https://support.google.com/googleplay/android-developer/answer/14151465

1. In the closed test track open **Testers** and make an email list. Add **at least 12 Gmail addresses** (aim for 15 to 20, since people drop out). The address must be the Google account the person uses on their Android phone.
2. Copy the **opt-in link** from the track and send it to each tester. They must open it on their phone, press **Become a tester**, then install from the Play link. It can take a few hours before the link works.
3. Ask each tester to open the app at least once or twice during the 14 days. Sources outside Google say active testers help the application; this is not a rule I can confirm. **CHECK**.
4. **Do not upload new builds** mid-test unless you must. Do not remove testers, and do not let anyone leave the test. Reports say a gap restarts the 14 days. Official wording is "continuously for 14 days", so treat any gap as a restart.

### Day-by-day checklist
- Day 0: 12 or more testers have opted in. Write the date down.
- Day 1: confirm every tester can install. Chase the ones who cannot.
- Days 2 to 6: ask testers for one piece of feedback each (the feedback form in the app is fine).
- Day 7: count testers still opted in. If under 12 add more now; adding people is safe, removing is not.
- Days 8 to 13: do nothing risky. No new builds, no changing the track.
- Day 14: check the count is still 12 or more. The apply button needs the full 14 days.
- Day 15: apply for production (step 5).

## Step 5. Apply for production access

1. In Play Console, on the Dashboard or Closed testing page, press **Apply for production** once Play shows it is available.
2. Expect questions in three parts. I cannot see the exact form until you reach it, so these are the likely areas. **CHECK**:
   - About your closed test: how you found testers, how many, how they used the app.
   - About the app: who it is for, what it does, what value it gives.
   - About your production readiness: what feedback you got, what you changed, how you will keep improving.
3. Answer honestly and plainly. A good short answer: "Minifolio is a free tracker for miniature painters. Testers added models and recipes and sent feedback through the in-app form. I changed X after their feedback." Ask me to help word each answer, and tell me what you actually changed after feedback.
4. Wait for Google's reply. If rejected, fix what they name and apply again. Reports say a rejection can restart the test. **CHECK**.

## Privacy page wording to approve later (not applied)

Proposed lines to add to the privacy page once the Android app is live. I have **not** changed the page:

> The Android app is the same Minifolio as the website, wrapped so it can be installed from Google Play. It collects nothing extra.
> Everything above also applies in the app: your collection stays on your device, and the only things received are the three services listed.

If you pick a public contact email, the "Who runs it" line should name it too. Tell me which you prefer.
