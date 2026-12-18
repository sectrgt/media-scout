"""
Scoring engine package — deterministic-first recommendation pipeline.

Implemented in Stage 3. Contains:
- Profile builder (taste manifests from watch history)
- Candidate discovery (TMDb similar/genre/trending + LLM-suggested)
- Deterministic scoring algorithm
- Optional LLM scoring
- Diversity injection
- Dry run / approval workflow
- Outcome tracking
"""
