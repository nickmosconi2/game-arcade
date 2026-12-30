# Friends Only

Instagram with only your messages and posts from people you follow. No ads, no suggested posts, no Reels feed, no Explore.
It is for your own phone and is not connected to Instagram or Meta.

The filter is one file, `friends-only.user.js`. The iPhone app (`app/`) and the Pixel app (`android/`) both use it, and it also runs in a browser.

## Build the apps

Put this folder in a **public** GitHub repository, with the files at the top level. GitHub builds both apps for free (Actions tab) and puts them under Releases: `FriendsOnly.ipa` for the iPhone, `FriendsOnly.apk` for the Pixel.

## Pixel (any Android 9 or newer)

1. On the phone, open the release page in Chrome and download `FriendsOnly.apk`.
2. Open it. Android asks once to allow installs from Chrome. Allow it, then tap Install.
3. Open Friends Only and sign in to Instagram.

The app does not expire. Google is adding a check in 2027 for apps from developers it has not verified. Where that applies, you do a one-time setup with a 24-hour wait, or install by cable with adb.

To install a newer build over an old one, uninstall the old one first and sign in again. Filter fixes do not need this.

No app at all: Firefox for Android with the Violentmonkey add-on can run the filter. Make a new script there and paste in `friends-only.user.js`.

## iPhone, way 1: Safari (about 10 minutes, on the phone)

1. Install **Userscripts** from the App Store. Open it and choose a folder for scripts.
2. Save `friends-only.user.js` into that folder with the Files app.
3. Go to Settings > Apps > Safari > Extensions > Userscripts. Turn it on and allow it on instagram.com.
4. In Safari, type `instagram.com` in the address bar and sign in. Open the extensions button in the address bar and tap Userscripts once, so it finds the new file. Then reload the page.
5. Tap Share > Add to Home Screen and turn **Open as Web App off**. With it on, the filter does not run.

## iPhone, way 2: a real app (needs your Windows PC)

1. Build the apps as above and download `FriendsOnly.ipa` on the PC.
2. On the PC, install Sideloadly from sideloadly.io, plus iTunes and iCloud from Apple's website (not the Microsoft Store versions).
3. Connect the iPhone by cable, drop `FriendsOnly.ipa` into Sideloadly, turn on automatic refresh and press Start. You type your Apple Account password into Sideloadly yourself.
4. On the iPhone, trust your account in Settings > General > VPN & Device Management. Turn on Developer Mode in Settings > Privacy & Security.
5. Open Friends Only and sign in to Instagram.

A free Apple Account signs an app for 7 days. Sideloadly renews it by itself while the PC is on and can reach the phone by Wi-Fi or cable. If it runs out, the app will not open until it is renewed.

## iPhone: make the Instagram icon open this instead

Useful if you keep the Instagram app for its message alerts. (With Instagram deleted, skip this.)

1. Shortcuts > Automation > + > App. Choose Instagram, **Is Opened**, **Run Immediately**.
2. Add the action **Open URLs** with one of these:
   - the app: `friendsonly://messages` (or `friendsonly://friends`)
   - Safari: `x-safari-https://www.instagram.com/direct/inbox/`
3. In the Instagram app, turn off every notification except messages.

## Your choices

At the top of `friends-only.user.js`:

- `stories: true` shows the stories row.
- `search: true` lets you look up accounts. The Explore grid stays blocked.
- `FEED_OF = 'favorites'` narrows the feed to your Instagram Favorites list, if you follow many brands or creators.

After a change, raise `@version`. The app fetches the newer file from your repository and uses it the next time it starts.

## Limits

- Labels such as "Sponsored" are recognised in English only.
- Instagram changes its website. If something slips through, the script needs a fix.
- None of these versions can send notifications.

## Test

`python3 tests/test_filter.py` runs the filter as an iPhone and as a Pixel, against a stand-in for Instagram's phone site, not the real one.

Ideas about how Instagram's phone site behaves came from two MIT-licensed projects: GeckoKing9/insta-safari and SmaranKudapa/Instaclean.
