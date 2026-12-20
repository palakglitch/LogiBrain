# Likely viva questions and honest answers
**Is the AI real or fake?** The models are real: a Random Forest is trained and evaluated, and a text classifier is trained on example phrases. The data they learn from is synthetic, and we say so on the AI model page.

**Why synthetic data?** Real courier data is private. We generated it from delivery rules (distance, hubs, traffic, weekends, delays) plus random noise, with a fixed seed so results repeat.

**Why is R2 so high (about 0.96)?** Because the data was generated from rules the model can learn. It proves the pipeline works, not that real deliveries would be this predictable.

**Why a Random Forest?** It handles mixed numeric features without scaling, resists overfitting, gives feature importance, and its trees give a spread we use as the likely range.

**What does the likely range mean?** The 10th to 90th percentile of the predictions of the 150 individual trees. It shows uncertainty but is not a calibrated guarantee.

**What are MAE, RMSE, R2?** MAE: average error in hours. RMSE: like MAE but punishes big misses. R2: share of variation the model explains.

**Why did you compare with a baseline?** To show the model beats guessing the average (about 14 hours error vs about 2.3).

**How does the assistant avoid making things up?** The classifier only picks the topic. The answer text is built from the logged-in customer's database rows. If it doesn't know (cause of a delay, unknown ID, off-topic), it says so.

**How is customer data protected?** Hashed passwords, CSRF tokens, parameterised SQL, per-customer queries, login attempt limit.

**How do real orders work?** The customer enters a tracking number. LOGIBRAIN asks a tracking service (Ship24) for its real status and events, stores them, and shows them on the timeline. We never touch the courier's systems directly.

**What would you still improve?** Train the delivery model on real delivery history, use live traffic and weather, send the chosen slot to the courier, and send email or SMS alerts.

**What are the weaknesses?** Straight-line map routes, fixed traffic assumption, a small intent dataset (about 74% cross-validated), in-memory login limiter, prototype password reset.
