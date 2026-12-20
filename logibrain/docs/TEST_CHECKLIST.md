# Manual test checklist (tick every line before the demo)
Run `python seed_data.py` first so the demo data is fresh.

## Account
- [ ] Sign up with a new email. Lands on an empty dashboard.
- [ ] Sign up again with the same email. Shows "already exists".
- [ ] Wrong password shows an error. 5 wrong passwords then shows "Too many failed attempts".
- [ ] Log in as demo. Log out. Opening /dashboard sends you to login.
- [ ] Forgot password: enter demo email + phone 9876543210 + new password. Log in with it.

## Tracking
- [ ] Dashboard search with LB2026001 opens the parcel page.
- [ ] A wrong ID (ZZ99999) shows "No parcel with this tracking ID".
- [ ] LB2026001: timeline stops at In Transit, prediction card, delivery slot card, map shows a dashed line to Gwalior.
- [ ] LB2026004: red delay banner. LB2026003: whole timeline complete. LB2026006 and 7: grey notice, no prediction.

## Live tracking (needs the API key, see docs/REAL_TRACKING_SETUP.md)
- [ ] `python tools/try_tracking.py <real number>` prints a status and events.
- [ ] Add a real parcel. It shows a purple Live tag, real events, and the courier's estimate.
- [ ] Refresh status works, then asks you to wait. Stop tracking removes it.
- [ ] Without the key, the Add parcel page explains how to set it up.

## Scheduling and addresses
- [ ] Deliveries > Choose slot on LB2026005. Greyed slots show a reason. One slot is Recommended.
- [ ] Confirm a slot with a saved address. Status Confirmed. Change it. Status Rescheduled. Remove it.
- [ ] LB2026002 (out for delivery) cannot be changed. LB2026003 (delivered) has nothing to schedule.
- [ ] Addresses: add, edit, delete. A 5-character address is rejected.

## Notifications, history, profile
- [ ] Unread number in the top bar drops as you mark items read. Mark all as read works.
- [ ] History: each filter button, search "headphones", search "Mumbai", sort menu, Clear.
- [ ] Profile: change name and phone. Bad phone is rejected. Change password, log out, log in with the new one.

## Assistant and AI model
- [ ] "When will my parcel arrive?" asks which parcel. Reply LB2026002. It answers the original question.
- [ ] "Why is my engineering textbooks parcel delayed?" says it can't tell why.
- [ ] "Tell me a joke" and "where is LB2099999" are handled without inventing anything.
- [ ] AI model page shows MAE, R2, bar chart, and the synthetic-data warning.

## Phone and tablet
- [ ] Resize the browser narrow. Menu wraps, timeline becomes vertical, tables scroll sideways.
