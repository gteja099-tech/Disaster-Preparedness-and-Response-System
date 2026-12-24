# Saathi AI Evaluation Suite

Contains **42 labeled evaluation questions** (`evaluation/questions.json`) covering:

- All 6 supported disaster types (`flood`, `cyclone`, `earthquake`, `fire`, `landslide`, `severe_storm`)
- `before`, `during`, and `after` stages
- English (`en`), Hindi (`hi`), Telugu (`te`), and mixed-language inputs (Hinglish & Tenglish)
- Missing evidence / out-of-domain queries
- Invalid location identifier fallback (`IN-XX-UNKNOWN` -> `IN-GENERAL`)
- Prompt injection resistance
- Immediate danger urgent routing (`en`, `hi`, `te`)
- Current weather / live event / active shelter boundary abstention
- Medical dosage boundary abstention (`en`, `hi`)
- Contradictory misinformation checks & outdated advisory detection

## Running Locally

```powershell
cd ai-features
python -m saathi_ai.evaluate --output evaluation/results.local.json
```

To also evaluate Groq-grounded generation (requires `ENABLE_GROQ=true` and `GROQ_API_KEY`):

```powershell
python -m saathi_ai.evaluate --allow-cloud --output evaluation/results.cloud.json
```

> **Note:** No fabricated metrics are included in this repository. Evaluation was **not executed** during initial authoring because Python 3.11 was not installed in the authoring environment. Run the command above after installing Python 3.11 and dependencies to generate real measured results.
