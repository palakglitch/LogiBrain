"""Training phrases for the assistant's intent classifier (what the customer is asking)."""
INTENTS = {
    "where_parcel": [
        "where is my parcel", "where is my package", "where is my order", "track my parcel",
        "track my order", "current location of my parcel", "what is the status of my parcel",
        "where is my delivery now", "show me where my package is", "has my parcel left the warehouse",
        "what is happening with my order", "latest update on my parcel", "parcel location",
        "check my parcel status", "where did my order reach", "which city is my parcel in",
        "status of my shipment", "track it", "where is it now", "status please", 
    ],
    "eta": [
        "when will my parcel arrive", "when will my order be delivered", "expected delivery date",
        "what is the estimated delivery time", "how long will my parcel take",
        "when can I expect my package", "eta for my parcel", "what time will it arrive",
        "how many days until delivery", "when is my delivery coming", "predict my delivery time",
        "what is the arrival time of my order", "will it come today", "will my parcel arrive tomorrow",
        "delivery date please", "when will it reach me",
    ],
    "delay_reason": [
        "why is my parcel delayed", "why is my order late", "why has my parcel not arrived",
        "what caused the delay", "is my parcel delayed", "my package is taking too long",
        "why is it taking so long", "reason for the delay in my delivery", "why is my delivery late",
        "my parcel is stuck", "parcel has not moved for days", "what is the delay",
        "is there a delay with my shipment", "why hasn't my order come yet",
    ],
    "reschedule": [
        "how can i reschedule delivery", "how do i change my delivery time", "change the delivery slot",
        "i want to pick a delivery slot", "can i choose a different delivery date",
        "reschedule my parcel", "how to book a delivery time", "i will not be home can i move the delivery",
        "postpone my delivery", "select a convenient time for delivery", "how can i schedule my delivery",
        "i want delivery in the evening", "change delivery date", "how do i reschedule",
    ],
    "change_address": [
        "how can i change my delivery address", "update the delivery address",
        "deliver to a different address", "i moved can you change the address", "edit my address",
        "send my parcel to my college address", "change address of my order", "how do i add a new address",
        "wrong address on my order", "deliver my parcel to my office", "how can i change address",
    ],
    "status_meaning": [
        "what does out for delivery mean", "what does in transit mean", "explain the tracking status",
        "what does shipped mean", "what is the meaning of delivery attempted", "what does processing mean",
        "what does order confirmed mean", "explain delayed status", "what do the statuses mean",
        "what is the meaning of this status", "tracking status meanings", "what does delivered mean",
        "what is delivery attempted", "meaning of out for delivery", "what does this status mean",
    ],
    "my_parcels": [
        "show my parcels", "list all my orders", "how many parcels do i have", "which parcels are active",
        "what parcels are on the way", "show my active parcels", "my orders", "what is coming for me",
        "list my deliveries", "how many parcels are delayed", "do i have any parcels in transit",
        "show all my parcels",
    ],
    "delivered_check": [
        "has my parcel been delivered", "did my order arrive", "is my package delivered",
        "was my parcel delivered", "it says delivered but i did not get it", "did i receive my parcel",
        "has it been delivered yet", "is my order already delivered",
    ],
    "slot_info": [
        "what is my delivery slot", "when is my scheduled delivery", "what time slot did i choose",
        "show my scheduled delivery", "which slot did i book", "my delivery schedule",
        "do i have a delivery slot booked", "what is my preferred delivery time",
        "what slot is booked for my parcel", "show my booked delivery slot",
    ],
    "notifications_q": [
        "do i have any notifications", "show my notifications", "any new updates",
        "what are my unread notifications", "any alerts for my parcels", "check my notifications",
        "new messages about my parcels", "do i have unread notifications",
    ],
    "how_predict": [
        "how do you predict delivery time", "how does the prediction work",
        "how accurate is the delivery estimate", "what model do you use", "is the estimate ai based",
        "how is the eta calculated", "explain the delivery prediction", "what algorithm predicts delivery",
        "how reliable is the prediction", "is the prediction real time",
    ],
    "help": [
        "what can you do", "help", "how can you help me", "what questions can i ask",
        "show me what you can do", "how do i use this assistant", "help me", "what are your features",
    ],
    "greeting": [
        "hi", "hello", "hey", "good morning", "good evening", "hello assistant", "hi there",
        "hey there", "namaste", "hi assistant",
    ],
    "thanks": [
        "thanks", "thank you", "thanks a lot", "thank you so much", "ok thanks", "great thanks",
        "that helps thank you", "cheers", "awesome thanks", "ok got it thanks",
    ],
    "out_of_scope": [
        "tell me a joke", "what is the weather today", "who won the cricket match", "write a python program",
        "what is the capital of france", "recommend a movie", "what is your favourite colour",
        "how do i cook pasta", "tell me a story", "who is the prime minister", "translate this to french",
        "what is two plus two", "play some music", "what is the stock price", "solve this math problem",
    ],
}
