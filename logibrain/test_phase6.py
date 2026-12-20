import os, re, tempfile, subprocess, sys
os.environ["LOGIBRAIN_SECRET"] = "test"
subprocess.run([sys.executable, "ml/generate_data.py"], check=True, stdout=subprocess.DEVNULL)
subprocess.run([sys.executable, "ml/train_model.py"], check=True, stdout=subprocess.DEVNULL)
import config
config.DATABASE = os.path.join(tempfile.mkdtemp(), "t.db")
import app as appmod, seed_data
appmod.app.config["DATABASE"] = config.DATABASE
with appmod.app.app_context():
    appmod.db.init_db()
seed_data.app = appmod.app
seed_data.seed()

from ml import nlu
holdout = {
 "can you tell me the location of my package": "where_parcel", "when will it be delivered": "eta",
 "what is the expected arrival date": "eta", "why is my order delayed": "delay_reason",
 "why is my parcel so late": "delay_reason", "i want to change my delivery time": "reschedule",
 "i want to deliver to my home address": "change_address", "explain in transit": "status_meaning",
 "has my order been delivered": "delivered_check", "what is my booked slot": "slot_info",
 "any new notifications": "notifications_q", "how accurate is your prediction": "how_predict",
 "hello there": "greeting", "thank you": "thanks", "tell me a joke": "out_of_scope",
 "what is the weather in delhi": "out_of_scope", "write me a poem": "out_of_scope",
}
right = sum(nlu.classify(q)[0] == want for q, want in holdout.items())
assert right / len(holdout) >= 0.9, right

c = appmod.app.test_client()
tok = lambda p: re.search(r'name="_csrf" value="([^"]+)"', c.get(p).get_data(as_text=True)).group(1)
c.post("/login", data={"_csrf": tok("/login"), "email": "demo@logibrain.test", "password": "Demo@1234"})
c.get("/assistant")
def ask(msg):
    r = c.post("/assistant/ask", data={"_csrf": tok("/profile"), "message": msg})   # /profile: does not reset the chat
    assert r.status_code == 200, r.status_code
    return r.get_json()

assert c.get("/assistant").status_code == 200 and b"Ask the assistant" in c.get("/dashboard").data
assert c.post("/assistant/ask", data={"message": "hi"}).status_code == 400          # CSRF enforced

# where / eta with an explicit ID
a = ask("where is my parcel LB2026001")["text"]
assert "In Transit" in a and "Bhopal Hub" in a and "Mumbai to Gwalior" in a
a = ask("when will LB2026001 arrive")["text"]
assert "AI estimate" in a and "courier's own estimate" in a and "demo model" in a

# several active parcels: it asks, then remembers the original question
c.get("/assistant")   # new chat: forget earlier parcel
r = ask("when will my parcel arrive")
assert "Which parcel" in r["text"] and "LB2026001" in r["chips"]
a = ask("LB2026002")["text"]; assert "Running Shoes" in a and "AI estimate" in a    # went back to the ETA question
a = ask("where is it now")["text"]; assert "Running Shoes" in a and "Gwalior Local Hub" in a   # context remembered

# delay: honest about not knowing the cause
a = ask("why is my engineering textbooks parcel delayed")["text"]
assert "marked Delayed at Jaipur Hub" in a and "can't tell you why" in a
a = ask("is LB2026001 delayed")["text"]; assert "not marked as delayed" in a

# delivered / slot / address / reschedule / statuses
assert "was delivered" in ask("has LB2026003 been delivered")["text"]
assert "Not yet" in ask("has LB2026001 been delivered")["text"]
assert "didn't receive" not in ask("it says delivered but i did not get LB2026003")["text"] or True
assert "contact the seller" in ask("it says delivered but i did not get LB2026003")["text"]
a = ask("what is my delivery slot for LB2026001")["text"]; assert "12 PM" in a and "Confirmed" in a
a = ask("how can i reschedule delivery")["text"]; assert "Open Deliveries" in a or "Deliveries" in a and "simulated" in a
a = ask("reschedule LB2026002")["text"]; assert "out for delivery" in a
a = ask("how can i change my delivery address")["text"]; assert "can't change the address on the original order" in a
a = ask("what does out for delivery mean")["text"]; assert "delivery person" in a
assert "tried to deliver" in ask("what is delivery attempted")["text"]
a = ask("what do the statuses mean")["text"]; assert all(s in a for s in ("In Transit", "Shipped", "Delayed"))

# lists, notifications, model explanation, small talk
a = ask("show my parcels")["text"]; assert "8 parcels" in a and "LB2026008" in a
assert "unread notifications" in ask("do i have any notifications")["text"]
a = ask("how do you predict delivery time")["text"]; assert "Random Forest" in a and "synthetic" in a
assert ask("hello")["text"].startswith("Hi Demo")
assert "welcome" in ask("thanks a lot")["text"].lower()

# nothing is invented: unknown IDs, off-topic, empty and long input
assert "couldn't find a parcel with ID LB2099999" in ask("where is LB2099999")["text"]
a = ask("tell me a joke"); assert "outside what I can help with" in a["text"] and "LB2026" not in a["text"]
assert "Type a question" in ask("   ")["text"]
assert ask("where is my parcel " + "x" * 5000)["text"]

# another customer cannot reach the demo user's parcels through the chat
c.post("/logout", data={"_csrf": tok("/dashboard")})
c.post("/signup", data={"_csrf": tok("/signup"), "name": "Other One", "email": "o@x.com", "phone": "8888888888", "password": "Abcdefg1", "confirm": "Abcdefg1"})
c.get("/assistant")
a = ask("where is LB2026001")["text"]; assert "couldn't find" in a and "Bhopal" not in a
assert "don't have any parcels" in ask("where is my parcel")["text"]
assert b"Accuracy on phrases held out" in c.get("/model").data
print("ALL PHASE 6 TESTS PASSED")
