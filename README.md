<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./assets/hero-dark-portrait.svg">
  <source media="(max-width: 600px)" srcset="./assets/hero-light-portrait.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./assets/hero-dark.svg">
  <img alt="Lidar-style scene: a self-driving car's scanner finds four objects, each a project of mine (DMV audit tool, OncoVision, Formula Slug telemetry, XAI research), with a short reason next to each." src="./assets/hero-light.svg" width="100%">
</picture>

I'm a CS student at UC Santa Cruz. Right now I build LLM tools the California DMV actually uses, and I research how self-driving cars can explain their decisions.

I got into CS because it's open-ended. You can build almost anything with code.

[portfolio](https://praneethmandalapu.github.io)

## Decision log

What I worked on, why I made the call I did, and what came of it.

<a href="https://www.dmv.ca.gov">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./assets/log/dmv-dark-portrait.svg">
  <source media="(max-width: 600px)" srcset="./assets/log/dmv-light-portrait.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./assets/log/dmv-dark.svg">
  <img alt="California DMV, Software Engineering Intern: Ship an LLM audit tool auditors can trust. Adopted by the audit team · 750+ auditor hrs/yr saved." src="./assets/log/dmv-light.svg" width="100%">
</picture>
</a>

<details>
<summary>More on California DMV</summary>

- Containerized Python/FastAPI service that audits truck trip logs against Google Maps routes.
- OCRs PDFs (RapidOCR/Tesseract) and uses an LLM judge to filter out irrelevant fields.
- Rule-based PII stripping before every model call. Adopted by the audit team, saving 750+ auditor hours a year.
- Test harness checks extractions against 500+ auditor-verified records and matches every field on PDF audits.
- Integrated existing fingerprint scanners with Salesforce Cloud, cutting about 2 minutes of manual work per counter visit.
- Building a customer-facing PWA chatbot to replace DMV QR codes and track each customer's completed steps.
- Built Tableau dashboards on S3 / Athena / Snowflake / Redshift, escalated to Director level.

</details>

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./assets/log/xai-dark-portrait.svg">
  <source media="(max-width: 600px)" srcset="./assets/log/xai-light-portrait.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./assets/log/xai-dark.svg">
  <img alt="UCSC XAI Lab, Research Auditor, Explainable AI for Autonomous Vehicles: Study how AVs can explain their own mistakes. In progress, using BDD-X data and V&V stress tests." src="./assets/log/xai-light.svg" width="100%">
</picture>

<details>
<summary>More on UCSC XAI Lab</summary>

- Studying XAI methods for catching autonomous-vehicle errors using BDD-X data and V&V stress tests.

</details>

<a href="https://formulaslug.com">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./assets/log/fs-dark-portrait.svg">
  <source media="(max-width: 600px)" srcset="./assets/log/fs-light-portrait.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./assets/log/fs-dark.svg">
  <img alt="Formula Slug, Data Systems & Telemetry Engineer: Trust the car's data before anyone analyzes it. 3M+ CAN data points parsed · 15+ contributors on one Git flow." src="./assets/log/fs-light.svg" width="100%">
</picture>
</a>

<details>
<summary>More on Formula Slug</summary>

- Python ETL pipelines parsing 3M+ CAN bus data points, with schema checks isolating corrupted packets.
- Battery thermal models in Python and C++ for pack heat dissipation, helping optimize power on straightaways.
- Managed branching, code review, and release tagging in Git across 15+ software and hardware contributors.
- Code: [praneethmandalapu-onboarding-fs25](https://github.com/praneethmandalapu/praneethmandalapu-onboarding-fs25)

</details>

<a href="https://peoplesense.ai">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./assets/log/peoplesense-dark-portrait.svg">
  <source media="(max-width: 600px)" srcset="./assets/log/peoplesense-light-portrait.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./assets/log/peoplesense-dark.svg">
  <img alt="PeopleSense.ai, Engineering Intern: Automate the checks nobody wanted to run by hand. Per-device verification 45 → under 8 min across 50+ nodes." src="./assets/log/peoplesense-light.svg" width="100%">
</picture>
</a>

<details>
<summary>More on PeopleSense.ai</summary>

- Automated hardware validation, network diagnostics, and firmware flashing across 50+ Linux IoT nodes in Python and Bash.
- Cut per-device verification from 45 to under 8 minutes.
- Pitched a phone-based BLE/Wi-Fi scanning extension to the sensing SDK.

</details>

## OncoVision

<a href="https://github.com/bmvinesh/oncovision">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./assets/oncovision-dark-portrait.svg">
  <source media="(max-width: 600px)" srcset="./assets/oncovision-light-portrait.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./assets/oncovision-dark.svg">
  <img alt="OncoVision, 4th of 300+ · ASUS x NVIDIA AI Hackathon: simulated tumour growth over 180 days for one patient under two what-if plans. Modelled burden rises +247% with no further treatment and +109% with TMZ + TTFields. Illustrative research simulation, not a prediction." src="./assets/oncovision-light.svg" width="100%">
</picture>
</a>

Glioma growth forecasting, fully on-device. **4th of 300+ · ASUS x NVIDIA AI Hackathon.** I built it end to end.

- Batched 3D reaction-diffusion solver in PyTorch/CUDA, 7x faster than NumPy.
- 33B-parameter LLM served on-device at 69 tokens/s, so no patient data left the machine.
- Rule-based judge removed 442 of 456 injected errors in the LLM's explanations, with zero false alarms.

<details>
<summary>How it works</summary>

- Built end to end on an NVIDIA GB10 (ASUS Ascent GX10) with a 3D viewer.
- XGBoost risk and growth models trained on 676 patients; pooled AUC 0.74 on held-out data.
- Started as [OncoPulse](https://github.com/praneethmandalapu/QBIHack) on a MacBook Air with 20 hand-picked patients.

It's a research demo, not for clinical use.

</details>

## Other things I've built

- **[OncoPulse](https://github.com/praneethmandalapu/QBIHack)**: The first version, on an M4 MacBook Air. Breast (TCGA-BRCA) plus brain glioma (UCSF-LPTDG), 20 hand-picked patients. GitHub Pages viewer built from docs/index.html.
- **PitWall** (in progress): Real-time EV telemetry platform. Streams 18 CAN signals at 10 Hz through Redis Streams and WebSockets at 100 ms latency. Every run stored in TimescaleDB for replay and run-to-run comparison.
- **[praneethmandalapu.github.io](https://github.com/praneethmandalapu/praneethmandalapu.github.io)**: Portfolio site (TypeScript).
- **[pmcposthog](https://github.com/praneethmandalapu/pmcposthog)**: Crew, a student prototype of a PostHog feature, on sample data.

## Tools

Mostly Python. Also C, C++, SQL, Bash, RISC-V Assembly, TypeScript. NumPy, Pandas, PyTorch, scikit-learn, XGBoost, SciPy, Docker, AWS (S3, Athena), CUDA, and a lot of Linux.

## Telemetry

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./generated/telemetry-dark-portrait.svg">
  <source media="(max-width: 600px)" srcset="./generated/telemetry-light-portrait.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./generated/telemetry-dark.svg">
  <img alt="Live telemetry strip: my last push, what I'm on this week, public contributions over the last 30 days, and languages by bytes." src="./generated/telemetry-light.svg" width="100%">
</picture>

## Route planner

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./generated/planner-dark-portrait.svg">
  <source media="(max-width: 600px)" srcset="./generated/planner-light-portrait.svg">
  <source media="(prefers-color-scheme: dark)" srcset="./generated/planner-dark.svg">
  <img alt="Route planner: my public contribution calendar drawn as an occupancy grid, with an A* planner driving through my busiest days in date order." src="./generated/planner-light.svg" width="100%">
</picture>

My contribution calendar as an occupancy grid. Weeks run left to right and weekdays are lanes. An A* planner visits my busiest days in date order, and changing lanes costs more than driving straight. Both panels rebuild every morning from public GitHub data.
