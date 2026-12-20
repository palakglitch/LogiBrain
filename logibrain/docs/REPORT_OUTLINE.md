# Report outline (about 25 to 30 pages)
1. **Title page and certificate.** Project name, tagline, college, branch, team, guide.
2. **Abstract** (150 words). Problem, solution, AI parts, result (MAE and R2 from your model page).
3. **Introduction.** Why parcel tracking frustrates customers. The three questions: where, when, how to receive it conveniently.
4. **Problem statement.** The 7 problems from your project brief.
5. **Objectives and scope.** Customer-facing only, not an admin system. What is simulated.
6. **Literature or existing systems.** Courier tracking pages, e-commerce apps. What they lack.
7. **System design.** Architecture diagram (Customer, Frontend, Flask, Database, AI module, Services). Use case diagram. Data flow diagram. ER diagram of the 6 tables (`schema.sql`).
8. **Technology stack.** Flask, SQLite, scikit-learn, Bootstrap, Leaflet, Chart.js, and why each was chosen.
9. **Implementation.** One section per module: authentication, tracking and timeline, prediction, scheduling, addresses, assistant, notifications, history, profile, map. Short code excerpts only.
10. **AI components.**
    - Delivery prediction: features, synthetic data generation, Random Forest, train/test split, MAE, RMSE, R2, cross-validation, baseline comparison, the likely range from tree spread.
    - Assistant: intent classifier (TF-IDF + Logistic Regression), answers built from database records, why it never invents updates.
11. **Security.** The list in README.
12. **Testing.** The 7 automated test files, the manual checklist, and a results table.
13. **Results and screenshots.** See list below.
14. **Limitations and future work.** Real courier API, real training data, live traffic, SMS and email alerts, a mobile app, a bigger intent dataset or a language model.
15. **Conclusion. References.**

## Screenshots to take (in this order)
Landing, signup, login, dashboard, track page, parcel details (timeline, prediction, map), delayed parcel, slot picker, confirmed slot, addresses, assistant conversation, notifications, history with a filter, profile, AI model page, terminal showing `python run_tests.py` passing.
