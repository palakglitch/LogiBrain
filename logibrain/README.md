# LOGIBRAIN
Smarter Tracking, Faster Deliveries, Better Experience.

A customer-facing parcel tracking, delivery prediction and scheduling web app.
B.Tech CSE (AI and ML), Project-Based Learning, Institute of Technology and Management, Gwalior.

**Demo parcels are sample data. Parcels tagged Live are real orders tracked through a third-party tracking API (17TRACK or Ship24). See `docs/REAL_TRACKING_SETUP.md`.**

## Run it

    python -m pip install --user -r requirements.txt
    python seed_data.py              (demo user + sample parcels)
    python ml/generate_data.py       (synthetic training data)
    python ml/train_model.py         (trains the Random Forest, prints MAE and R2)
    python app.py                    (open http://127.0.0.1:5000)

Demo login: demo@logibrain.test / Demo@1234
Check everything works: `python run_tests.py`
Set your own secret before any real use: `set LOGIBRAIN_SECRET=some-long-random-text` (Windows).

## Features
| Module | Where |
|---|---|
| Signup, login, logout, password reset, login attempt limit | `routes/auth.py` |
| Track by ID, details page, visual timeline | `routes/tracking.py` |
| **Add a real parcel by tracking number, refresh, stop tracking** | `routes/parcels.py`, `providers/` (17TRACK, Ship24) |
| AI delivery prediction (Random Forest) with likely range | `ml/`, parcel page |
| Route map (Leaflet + OpenStreetMap) | parcel page |
| Delivery slots, recommended slot, reschedule, remove | `routes/schedule.py` |
| Address book (add, edit, delete) | `routes/address.py` |
| AI assistant (intent classifier + answers from your data) | `chatbot.py`, `ml/nlu.py` |
| Notifications with unread count | `routes/notifications.py` |
| Delivery history with search, filters, sorting | `routes/history.py` |
| Profile, change password | `routes/profile.py` |
| Model accuracy page (Chart.js) | `routes/ai.py` |

## Folder structure
    app.py  config.py  db.py  schema.sql  seed_data.py  chatbot.py  run_tests.py
    routes/      one file per feature
    providers/   live tracking (Ship24) and saving results
    tools/       try_tracking.py checks the live connection
    ml/          features, data generator, training, predictor, intents, nlu
    templates/   page templates (base.html is the shared layout)
    static/      css and logo
    docs/        test checklist, report outline, viva questions

## Security
Passwords hashed (Werkzeug), CSRF token on every form, parameterised SQL everywhere, every parcel,
address, slot and notification query is limited to the logged-in customer, safe redirect after login,
failed-login limit, security headers, session cookies HttpOnly and SameSite.

## Honest limitations (say these in your report)
- Demo parcels and slot availability are simulated. Live parcels depend on a third-party tracking service: updates can lag, free plans are small, and coverage varies by courier.
- Slots chosen for live parcels are the customer's own reminder. They are not sent to the courier.
- The live connection was written from Ship24's documentation and tested with sample replies. Verify it with `python tools/try_tracking.py <number>`.
- The delivery model is trained on synthetic data. Its accuracy shows the pipeline works, not real-world accuracy.
- Traffic and the courier's past delays are fixed assumptions (no live feed).
- Map lines join hub cities in straight lines, not real roads. Only the prototype's list of Indian cities is mapped.
- The assistant understands 15 topics from about 180 example phrases (about 74% cross-validated accuracy).
- Password reset checks email plus phone. A real product would email a time-limited link.
- The login limiter is in memory and resets when the server restarts.
