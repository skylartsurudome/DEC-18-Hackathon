# Atlas: changes needed outside agents/atlas (proposals for the humans)

## 1. Ordinal should accept `AvailabilityRevisionRequest` (owner: Jared / Ordinal)

Atlas already sends `AgentRequest(contract="AvailabilityRevisionRequest")` to Ordinal (via
`jump_shared.runtime.call_agent`) when no configuration passes the hard constraints, and re-plans once if Ordinal
replies with a `SchedulingResult`. Today Ordinal's `HANDLERS` only accept `OrdinalInput` / `SchedulingRequest`, so
Atlas records "Ordinal could not revise" in `provenance.notes` and returns the plan with `revision_request` set.

Proposal: in `agents/ordinal/agent.py` add `"AvailabilityRevisionRequest": on_revision` that searches a wider range
(or relaxes `min_participants`) and returns a `SchedulingResult`. No contract change needed.

## 2. Optional: Synapse preference keys Atlas reads

Atlas reads `member_preferences[*].weights` defensively. Keys with dedicated features: `skiing`, `cozy_cabin`,
`photography`, `sledding`, `food`. Any other key is matched against the tags of what a person actually does
(activity tags, lodging features), e.g. `hot_tub`, `snowshoeing`, `views`, `adventure`. No change required.

## 3. None to shared contracts

Atlas uses only existing fields. Notes on semantics (for docs/INTEGRATION.md during integration):
- `SimulationResult.shortlisted` = candidates stress-tested by the Monte Carlo (top 50), not the 3 recommendations.
- `CandidateScore.cost_per_person` = highest individual share; `ExpenseBreakdown.per_person` = average.
- `ExperienceCandidate.end` = when the group is home (return departure + drive).
- REST/structured contracts accepted by Atlas: `AtlasInput`, `EventProposal`, `RSVP`, `ConfirmedEvent`.
