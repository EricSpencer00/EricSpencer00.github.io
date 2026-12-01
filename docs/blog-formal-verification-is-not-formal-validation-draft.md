# Formal Verification is Not Formal Validation

## TL;DR

To say software is "formally verified" usually carries the connotation that it is also correct in other respects. All formal verification certifies is that your specification has been proven to hold, not that you wrote the correct specification.

## Verification and validation

Verification asks whether the artifact satisfies its specification. A checker answers that. Validation asks whether the specification describes what you need. Only a person can answer that.

Formal validation is the part of validation that formal tools can do on the spec itself: reachability witnesses, known-bad scenarios, and mutation.

## Example

An elevator spec proves the doors never open while the car moves. It has no arrival action, so the car never reaches a floor. TLC passes. Add the invariant `floor # 1`. If TLC finds no violation, floor 1 is unreachable and the spec is wrong.

## Sources

- Boris Cherny, post of Sept 22, 2026: https://x.com/bcherny/status/2102543349102338309, and his follow-up of Sept 23.
- Hillel Wayne, thread of Oct 23, 2026 on the Anthropic and Theorem Labs post: https://x.com/hillelogram/status/2113646046840558000
- Hillel Wayne, *What TLA+ can and can't check*, Sept 30, 2026: https://buttondown.com/hillelwayne/archive/what-tla-can-and-cant-check/
- Anthropic, formal verification research post: https://www.anthropic.com/research/formal-verification
- Tsoukalas et al., AlphaProof Nexus, *Science*, Oct 8, 2026 (preprint arXiv:2605.22763).
- OpenAI math repository: https://github.com/openai/math
- NEAR Protocol on X, Sept 10, 2026.
- Alperen Keles, *Formal verification is not verifiable*: https://alperenkeles.com/posts/formal-verification-is-not-verifiable/
- Datadog, continuous formal spec validation: https://www.datadoghq.com/blog/engineering/continuous-formal-spec-validation/
- Bisharat et al., *Can LLMs Write Correct TLA+ Specifications?*, ICSOFT 2026, DOI 10.5220/0015070400004088
- Spencer et al., *TLA-Prover*, ICSOFT 2026, DOI 10.5220/0015234600004088
- Bisharat, Spencer et al., *TLA+-Bench*, arXiv:2607.23425
