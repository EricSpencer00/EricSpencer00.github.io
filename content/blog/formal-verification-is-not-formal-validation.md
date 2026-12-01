---
title: Formal Verification is Not Formal Validation
date: 2026-11-30
description: A verified spec proves the spec holds. It does not show the spec says what you meant, and a green checker run does not answer that.
slug: formal-verification-is-not-formal-validation
published: true
---

TLDR: Formally verified software does not mean that your software is bug-free. Formal validation ensures that your intent matches your specification. All that a formally verified specification passing assures is that your specification was correct, not that it was formally validated.

Alpoge drops 17.5 million lines of Lean4 last week, he claims to have solved the riemann hypothesis. The proof is larger than anyone has the willpower to verify by hand, but the Lean4 compiles without a ‘sorry’ meaning everything’s good?

![Schematic of the validation gap: the step from intent to specification is unchecked, while the kernel check confirms the proof matches its statement](/assets/articles/formal-verification/validation-gap.svg)

In my experience, I could write bookends of correct-looking spec, a ton of horse in the middle, and hide behind a reviewer’s effort to pass on a “LGTM.” Arguing about the visible, small things to fuss over is easier than trying to understand the hidden, larger picture and critique the direction of something. So, how do you validate such a large specification?

Originally, formal verification had the aura of being intimately close to a system. You would need to learn how to not only create or monitor your system, but also write the proof for it as well. This task was tedious but was recommended for nearly any software that touched money, lives, or the real world. Its different than a test, which only tests one result or outcome. Proofs capture more than assertions, whereas assertions could introduce false positives and true negatives from the other side, proofs ensure there’s no overlap between true and false. Think about this small test case:

```text
// returns true if number is even
assertTrue(isEven(64))
assertTrue(isEven(8))
assertTrue(isEven(256))
```

If you somehow messed up the implementation of the above, you may have the possibility of returning true for odd numbers. Or perhaps you may have only returned true for powers of 2. You would need to test both sides of an assertion and a comprehensive sample of each to be sure that your implementation was correct.

My point is, if you trust the test passing, you fool yourself had you not also checked the test itself matched the intent. When your Claude agent builds your website and creates 1,535 tests that all pass CI/CD but doesn’t test if the landing page renders, you may have had bad tests written for you.

The same goes for Alpoge’s Lean proof, if you cannot validate that the intent matches the specification (and therefore the specification into the implementation), then you cannot say that RH is solved. It’s why Nielsen critiqued Alpoge’s semantics of the proof. Lean’s geometric predicates accepted all arguments instead of a subset through a faulty implementation of intention (Mathlib’s maintainers say Alpoge’s implementation was actually correct).

All this to say: formal verification needs validating. Your intention must be properly modeled into a specification, that specification must match your intention 1 to 1. Then that specification must be run through a proof checker, which must also be bug free. Finally, your specification can be implemented, just watch out for any issues between the syntax and the bare metal of your machine. Whether formally verified kernels close that last gap is a separate question.

I work a lot with measuring LLM’s effectiveness on TLA+, the temporal logic of actions specification programming language. Temporal means liveness and safety are crucial: an action that is not intended to happen can never happen given this specification. Think of a microwave that never emits radiation while its door is open.

{{embed:microwave}}

My lab measured how effective models were at generating TLA+ specifications that passed the syntax checker (SANY) and the model checker (TLC).

The results were poor. Imagine the models of today failed to produce syntactically correct Python more than 80% of the time. While SANY cleared 80% in some cases, TLC never broke 50%. TLC passing is probably the only reason you even use TLA+. The models were tested in late 2025, but still are not 100% even until late 2026.

Earlier this year I was inspired by the DeepSeek-Prover by their research team. This fine tuned model would take your natural language and implement it into Lean4 code. The gap existed for TLA+. So, using a ton of resources from my school’s GPU clusters, I fine tuned my own model: chattla-20b, which was OpenAI’s gpt-oss-20b fine tuned on my lab’s public dataset. I got “better” results than untuned models, but my eval was still a subset of all the possible problems TLA+ could ever model. True deterministic TLA+ generation through an LLM was, in my intuition, impossible.

At the time, all I cared about was the syntax and model checkers to pass. In my mind, high percentage of SANY and TLC passing was a good thing, and it was. But overfitting to just this goal can provide some very obvious disadvantages which lets me tie this back to my point.

Consider this natural language specification:

> An elevator bank in a skyscraper routes waiting passengers through a bounded dispatch queue with backpressure: passengers move from the lobby pool into cars, and cars later discharge them at their floors, but no passenger is ever created or lost in transit. New boarding requests are admitted only while a car has spare room. One car controller can crash silently and simply stop accepting boardings, but the passengers it already holds remain accounted for. Across every step the total number of people equals those still in the lobby plus those currently riding. The safety concern is strict conservation of people.
>
> SAFETY PROPERTY: the count of people in the lobby plus the count riding in cars always equals the fixed building population.

Spec 1:

```tla
---- MODULE W4Od6m4p2t0 ----
EXTENDS Integers
VARIABLES lobby, riding, alive
Init == lobby = 3 /\ riding = 0 /\ alive = TRUE
Board == alive /\ lobby > 0 /\ riding < 3 /\ lobby' = lobby - 1 /\ riding' = (riding) + 1 /\ UNCHANGED alive
Discharge == riding > 0 /\ riding' = riding - 1 /\ lobby' = lobby + 1 /\ UNCHANGED alive
Crash == alive /\ alive' = FALSE /\ UNCHANGED <<lobby, riding>>
Idle == UNCHANGED <<lobby, riding, alive>>
Next == Board \/ Discharge \/ Crash \/ Idle
Spec == Init /\ [][Next]_<<lobby, riding, alive>>
PassengerConservation == lobby + riding = 3
====
```

```cfg
INIT Init
NEXT Next
INVARIANT PassengerConservation
```

Spec 2:

```tla
---- MODULE W4Od6m4p2t0 ----
EXTENDS Integers
VARIABLES lobby, riding, alive
Init == lobby = 3 /\ riding = 0 /\ alive = TRUE
Board == alive /\ lobby > 0 /\ riding < 3 /\ lobby' = lobby - 1 /\ riding' = (riding) + 1 /\ UNCHANGED alive
Discharge == riding > 0 /\ riding' = riding - 1 /\ lobby' = lobby + 1 /\ UNCHANGED alive
Crash == alive /\ alive' = FALSE /\ UNCHANGED <<lobby, riding>>
Idle == UNCHANGED <<lobby, riding, alive>>
Next == Board \/ Discharge \/ Crash \/ Idle
Spec == Init /\ [][Next]_<<lobby, riding, alive>>
PassengerConservation == TRUE
====
```

```cfg
INIT Init
NEXT Next
INVARIANT PassengerConservation
```

I apologize if this is your first time seeing TLA+, but briefly follow that these actions of logic are simply exploring the state space of the possible elevator positions and numbers of people. I would like to point out that both implementations do not fail TLC.

The last line is especially important, we want to ensure that this building’s population count accounts for people in the elevator. In specification 1, we properly model that the lobby and elevator should contain 3. However, in specification 2, the check is vacuous. A syntax check passes both, but the intentions differ on which is actually correct, i.e. validated.

Saying that my intended goal was achieved was correct. I did get higher amounts of TLC passing, but at the cost of throwing away accuracy and validation of the specifications. If you’re interested in how this was almost fixed, I brought it back to simple principles. I caught not only if the TLC passed, but if you purposely got it to fail, did it fail correctly? Putting ‘3’ into your isEven function should return False, So, you know you have grandly messed up had your function returned True.

The inspiration to write this article was inspired by Alperen Keles’ “Formal Verification is Not Verifiable” (https://alperenkeles.com/posts/formal-verification-is-not-verifiable/) where I add my experiences with TLA+.

## Sources

- Levent Alpöge, Remark (announcement note for the Lean 4 proof of the Riemann Hypothesis), Nov 20, 2026. https://alpo.ge/remark.pdf
- Lean FRO and Mathlib Initiative, "Lean verification of the Riemann Hypothesis," Nov 21, 2026. https://leanprover-community.github.io/blog/posts/riemann-hypothesis/
- J. L. Nielsen, "Invalidity of the Alpöge Proposed Proof of the Riemann Hypothesis," PhilArchive, 2026. https://philarchive.org/rec/NIEIOT-2
- "Does a Trivially True Predicate Invalidate a Kernel-Checked Proof? An Independent Build and Dependency Audit of the Alpöge Lean Archive for the Riemann Hypothesis," arXiv:2611.37492, 2026. https://arxiv.org/abs/2611.37492
- Alperen Keles, "Formal Verification is Not Verifiable." https://alperenkeles.com/posts/formal-verification-is-not-verifiable/
- Leslie Lamport, The TLA+ Home Page. https://lamport.azurewebsites.net/tla/tla.html
- Eric Spencer, "Interactive Microwave: TLA+ in the Browser," AI4FM blog, Apr 2026. https://ericspencer.us/ai4fm/posts/interactive-microwave-tla/
- AI4FM Research Group, Loyola University Chicago. https://ai4fm.cs.luc.edu
- AI4FM, LLM-based TLA+ specification generation evaluation (accepted 2026). https://ai4fm.cs.luc.edu/papers/llm-tla-evaluation/
- H. Xin et al., "DeepSeek-Prover: Advancing Theorem Proving in LLMs through Large-Scale Synthetic Data," arXiv:2405.14333, 2024. https://arxiv.org/abs/2405.14333
- OpenAI, gpt-oss-20b. https://huggingface.co/openai/gpt-oss-20b
- E. Spencer, chattla-20b. https://huggingface.co/EricSpencer00/chattla-20b
- AI4FM, "TLA-Prover: Fine-Tuning LLMs for Verifiable TLA+ Specification Synthesis," ICSOFT 2026. https://ai4fm.cs.luc.edu/papers/tla-prover/
- AI4FM, tla-w4-diamond-gold dataset (source of the elevator example, row 2). https://huggingface.co/datasets/EricSpencer00/tla-w4-diamond-gold
- "TLA+-Bench: An Execution-Grounded Benchmark and Dataset for Natural-Language to TLA+ Specification Generation," arXiv:2607.23425, 2026. https://arxiv.org/abs/2607.23425

## Extra reading

- Boris Cherny, post of Sept 22, 2026: https://x.com/bcherny/status/2102543349102338309
- Hillel Wayne, thread of Oct 23, 2026 on the Anthropic and Theorem Labs post: https://x.com/hillelogram/status/2113646046840558000
- Hillel Wayne, *What TLA+ can and can't check*, Sept 30, 2026: https://buttondown.com/hillelwayne/archive/what-tla-can-and-cant-check/
- Anthropic, formal verification research post: https://www.anthropic.com/research/formal-verification
- Alperen Keles, *Formal verification is not verifiable*: https://alperenkeles.com/posts/formal-verification-is-not-verifiable/
- Datadog, continuous formal spec validation: https://www.datadoghq.com/blog/engineering/continuous-formal-spec-validation/
- Bisharat et al., *Can LLMs Write Correct TLA+ Specifications?*, ICSOFT 2026, DOI 10.5220/0015070400004088
- Spencer et al., *TLA-Prover*, ICSOFT 2026, DOI 10.5220/0015234600004088
- Bisharat, Spencer et al., *TLA+-Bench*, arXiv:2607.23425
