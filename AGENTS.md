# Repository instructions

- Use English. Preserve learner ownership and identify AI assistance honestly.
- Read README.md and docs/setup.md before running commands. Apply bounded changes with focused validation; do not repeatedly re-fetch data or rebuild unchanged cloud models.
- Offline tests/demo use invented fixtures and never need FRED/Databricks credentials. Keep the synthetic demo separate from the live serving file.
- Application, dbt and Airflow environments remain separate and pinned. Do not silently upgrade or merge dependencies.
- Keep keys, tokens, passwords, private profiles, raw acquisition responses, notebook outputs and runtime databases out of version control. The deliberately selected sanitized dashboard/data/published.json presentation snapshot is allowed with source attribution. Other external datasets require a separate explicit decision.
- Real operations require the user's separately configured accounts and authorization. No paid resource, unattended schedule, push, account change or publication without explicit authorization.
- Preserve source attribution and data terms. An original-code license does not cover external datasets or third-party materials.
- Do not claim independent mastery, completed assessment or production reliability from passing tests alone.
