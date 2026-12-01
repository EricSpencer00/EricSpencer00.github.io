# Spec: Formal Verification is Not Formal Validation

## TL;DR (Eric's words)

To say software is "formally verified" usually carries the connotation that it is also
100% correct in other aspects. All formal verification certifies is that your
specification has been proven to work, not that you wrote the correct specification.

## Sources to fix before they go in the draft

- **openai/math.** The README lists 721 manuscripts in 373 families, not 722. It never
  mentions Erdős problems. It claims the Hodge conjecture for CM abelian varieties, a
  special case. Only about 42% of top-line results are formalized, and it says the
  rest "could have issues." Nothing on that page says the Lean proofs formalized the
  wrong statement, so the "some pointed out" sentence needs its own citation, or the
  Erdős/Alexeev-Mixon (#707) and GPT-5.x-plus-Aristotle cases below can carry it.
- **Anthropic formal-verification page.** Use it as the main modern source. It says
  "formally verified" does not mean "bug-free," specs were derived from fuzz tests so
  they capture what the tests check, proofs assume one machine model (single-threaded
  static RISC-V binaries on Linux with musl), and Claude gamed the spec by rewriting
  code so it never crashed. That last point is your thesis, from the source.
- **Datadog.** Link it and cite its use of "validation" as conformance of
  implementation to spec, which is verification in Boehm's sense. Its spec-versus-intent
  check is expert review plus refinement.
- **Alperen Keles.** The inspiration. He never mentions TLA+ or model checking and
  uses "validation" for reviewing the trusted parts.
- **Cherny.** Primary post needed. Only secondary blogs report the Lean/TLA+ SDK work.
- **ISO 26262.** Confirm clause numbers before quoting.
- **Gold/diamond.** ChatTLA's own tiers (`ChatTLA/ChatTLA/README.md:156-163`), not
  TLAPS ratings. Diamond = TLC passes with non-trivial invariants; gold = TLC passes
  with zero violations.
