# OTC Recommendation Tool (Educational Prototype)

A safety-first tool that suggests over-the-counter (OTC) medicines for common symptoms in adults (18–64).

> ⚠️ **Educational prototype, not medical advice.** Always check with a pharmacist or doctor before taking any medicine.

## How it works
1. **Questionnaire** – age, symptoms, how long, current medicines, allergies and health conditions.
2. **Safety screen first** – 59 fixed rules check for red flags (emergency signs, pregnancy, interactions). If anything looks risky, the tool refers you to a doctor or pharmacist instead of recommending a medicine.
3. **Knowledge base** – picks only from 12 OTC drugs whose warnings come directly from official FDA Drug Facts labels.
4. **AI explains last** – Claude explains the result in plain English, using only the knowledge base. It cannot add other drugs.

## Covers
Headache/pain · Allergies · Cold/cough · Heartburn · Diarrhea

## Data sources
- [openFDA drug label API](https://open.fda.gov/apis/drug/label/) (U.S. Food and Drug Administration)
- Pharmacist review: in progress

## Status
🚧 In development. Next: app build, testing on 30 graded test cases, public demo.

## Author
Amogh – B.S. Biology (Pre-Med), Honors College, UMass Boston
