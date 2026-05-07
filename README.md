# JobBridge (Naukri-like Job Portal) with UAN Validation

This project provides a minimal Naukri-style application where candidates can:
- search job listings,
- view role details,
- submit job applications,
- pass UAN validation before an application is accepted.

## Features
- Job search by keyword and location.
- Seed data for immediate testing.
- Candidate application form.
- UAN validation pipeline:
  - strict 12-digit format check,
  - optional external API integration through env vars,
  - local simulation fallback for development.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000

## Optional external UAN integration
Set these environment variables to validate against an actual verification service:

- `UAN_VALIDATION_API`: endpoint URL
- `UAN_VALIDATION_TOKEN`: bearer token

If not configured, the app runs in simulated verification mode.

## Notes
- This is a starter architecture for internship/demo usage.
- For production: add authentication, recruiter flows, resume uploads, and secure secrets management.
