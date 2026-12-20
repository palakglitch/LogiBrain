# Track your real orders (live tracking setup)

LOGIBRAIN asks a tracking service for the real status of a tracking number.
Two services are supported. You only need ONE key.

| Service | Environment variable | Notes |
|---|---|---|
| **17TRACK** (recommended) | `TRACK17_API_KEY` | Covers 3,500+ carriers. Check their site for the current free quota. |
| Ship24 | `SHIP24_API_KEY` | Needs the separate "Tracking API & Webhook (Per-shipment)" plan. The "All-in-one Tracking Solution" free plan does NOT include an API key. |

If both keys are set, 17TRACK is used (set `TRACKING_PROVIDER=ship24` to force Ship24).

## 1. Get a key
**17TRACK:** open api.17track.net/en (the **Get API Key** link in their documentation), sign up or log in,
then find the API key in the console (it may be called Security key, Access key or API key).
Docs: plus.17track.net/docs (LOGIBRAIN uses API version 2.4).
**Never put a key in your code, GitHub or screenshots.**

## 2. Give the key to LOGIBRAIN (Windows Command Prompt)
    cd C:\Users\DELL\logibrain
    set TRACK17_API_KEY=paste-your-key-here

This lasts only for that window. Start the app from the same window: `python app.py`.
(For permanent use: `setx TRACK17_API_KEY "paste-your-key-here"`, then open a NEW Command Prompt.)

## 3. Test the connection with one real tracking number
    python tools/try_tracking.py YOUR_TRACKING_NUMBER

You should see "Using: Track17Provider", the raw reply, then "WHAT LOGIBRAIN UNDERSTOOD".
- "rejected the API key": the key is wrong or not activated.
- "Couldn't reach": no internet, or the college network blocks it. Try a phone hotspot.
- A brand-new number may show status "Processing" with no events for a few minutes. Try again later.
- Status or events look wrong or empty although the courier site shows updates: copy the RAW REPLY
  (remove personal details, never the key) and send it so the reading code can be adjusted.

## If it says "Carrier cannot be detected"
17TRACK could not tell which courier owns the number. Give it the courier's 17TRACK code:
    python tools/try_tracking.py YOUR_NUMBER 100060        (100060 = Delhivery)
Find the code in the web address of the courier's page at 17track.net (for example
`.../carrierlist/international/100060-delhivery`). In the app, type it in the **Courier code** box.
Also check the number: an order ID or reference number is not a tracking number. Use the one the courier gave.

## 4. Use it
Log in, click **Add a real parcel**, enter the tracking number and a name. Use **Refresh status**
(allowed every 10 minutes). Up to 5 live parcels per customer. **Stop tracking** removes one.

## What to tell your teachers
- Real orders are tracked through a third-party tracking API.
- Updates come from the courier through that service, so they can lag.
- Slots chosen in LOGIBRAIN are your own reminder. They are not sent to the courier.
- The AI time estimate only works for routes between cities the prototype knows. Otherwise it shows a reason.
- Your tracking numbers are sent to the third-party service (mention this in your privacy section).
