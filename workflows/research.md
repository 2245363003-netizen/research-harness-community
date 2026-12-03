# Research workflow
1. Define topic, scope, exclusions, and measurable evidence criteria.
2. Build three levels: research dimension, answerable question, evidence requirement.
3. Check local library or record why unavailable; search bilingual terms and contrary findings. Record coverage and dates.
4. Screen metadata, manually select, independently verify publication identity. Read original sources; record version, page/section, quotation and interpretation.
5. For every leaf, record evidence and bounded counter-search; distinguish lack of evidence from contradictory evidence.
   Record a completed `found` entry with a resolution for each distinct anchored `counter` or
   `boundary` citekey for that leaf. Resolution scope is one paper per leaf. When a paper has
   multiple opposing claims or locators, address all of them in the resolution text and review
   them against the original source. The gate checks the question–paper binding and the
   presence of resolution text. Claim- and locator-level completeness requires human review.
   A completed `none` entry is valid only for a leaf without anchored opposition.
6. Compare methods and limitations, identify hypotheses and reproducibility tasks, never claim untested novelty.
7. Run report; independently review source meaning and acceptance criteria. Preserve incomplete states.

## Phase outputs

- Planning produces question IDs, acceptance criteria and a bounded search strategy. Use the research-planner skill.
- Discovery produces candidate batches plus scope and failure observations. Use the literature-review skill after explicit opt-in for public queries.
- Screening requires human selection. Verify title, author, year and version before claiming publication identity.
- Reading produces source locators and separate support, contradictions and boundaries. Use paper-deep-reading and evidence-audit when needed.
- Reproduction and synthesis reference existing evidence and label planned or incomplete work. Use reproducibility and knowledge-distillation as applicable.

Hand off with [handoff.schema.json](handoff.schema.json). Each observation should point to its evidence location. Keep pending items explicit and use `ready_for_human_review` only when the recipient has the artifacts needed for review. It describes handoff state and grants no scientific or release approval.
