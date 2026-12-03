# TrueMargin roadmap

Updated 3 December 2026 (retained-record reconciliation). [Current evidence](STATE.md) · [Claims](CLAIMS.md)

## Purpose

Build a reproducible evaluation toolkit and empirical study of local registration
quality: when does disagreement among registrations identify spatial error, when
does it miss that error, and how does it compare with cheaper signals?

The intended user is a registration researcher evaluating a quality signal.
A publishable comparative study is the research goal. A clinical product,
a new registration model and a claim that spread is calibrated probability are
outside the present scope.

## Milestones and decisions

| Milestone | Status | Work and completion evidence | Decision afterward |
| --- | --- | --- | --- |
| Controlled studies | Complete | Known-deformation ranking, failure analysis and separate calibration/evaluation results are retained in the [technical report](../docs/technical_report.md). | Preserve the positive associations, case reversals, conservative bounds and failed comparator runs together. |
| Recover real-image members | Published tolerance-pair recovery; later retained pilot record under reconciliation | The first field passed [cross-host recovery](CASE7_CROSS_HOST_RECOVERY_2026_10_10.md). The matched `1e-4`/`1e-5` tolerance pair differed by only `4.10e-12 mm` vector RMS; both reached the 15-iteration cap. The [current reconciliation](STATE.md#where-external-validation-stopped) reports no fresh field-byte verification. | Recover original artifacts and qualify the historical comparison while preserving producer identities. Preserve the published tolerance result and unknown disconnected outcomes. No automatic probe rerun. |
| Establish an affordable external study | Deferred pending artifact reconciliation, study definition and host qualification | The owner previously verified ten original DIR-Lab archives and paired 300-landmark entry metadata. That inventory is not a current-host availability or campaign-feasibility result. The prospective cohort is distinct from Learn2Reg. | Resolve original-artifact recovery, then qualify the actual host, retention plan and prospective study before further execution or outcome access. |
| Evaluate external error ranking | Not started | Run the frozen sensitivity signal and declared inverse-consistency, image-residual and Jacobian comparators on the prescribed eligible cases. Retain failures, missingness, patient-level summaries and all denominators. | Assess informativeness, blind spots and comparative cost. Do not select only successful registrations or treat landmarks as independent patients. |
| Deliver the evaluator and research report | Conditional on complete evidence | One documented supported-input workflow, explicit geometry/units, saved numerical outputs, reproducible figures, environment and data-access instructions. Contribution review against related work precedes a submission-ready manuscript. | A useful comparative or failure-analysis result may justify a paper. If novelty is insufficient, release a clearly bounded technical study rather than claiming a new method. |

## Current gate

Reconcile the later retained image-only pilot record with its original artifacts.
The earlier future-probe wording is superseded by this recovery task; it must not
be used to relaunch a historical probe. This update does not claim an independent
field-byte readback, convergence or external accuracy.

The current [partial-pilot verifier](../docs/campaign-cache.md#outcome-blind-diagnostics-for-a-partial-pilot)
requires the same producer commit. A historical comparison across commits must
preserve and independently qualify both producer identities; do not edit old
manifests or relax the frozen nine-member aggregator to force acceptance.

The historical ten-case archive/entry inventory is complete, while numerical landmarks remain
sealed. Qualify the current host and retention plan, and freeze any prospective DIR-Lab external analysis before outcome access,
without relabeling the original Learn2Reg study or changing accepted outcomes.
Full-cohort resources, scientific usefulness and landmark validation remain open.

## What would change the direction?

- **Compute or retention failure:** repair the execution/storage problem first;
  another full run is not the default response.
- **No advantage over inverse consistency:** retain that finding. Investigate
  whether the study establishes useful limits or complementary failure behavior;
  do not tune against the evaluated external outcomes to obtain a win.
- **Conservative or uninformative bounds:** keep coverage and radius together.
  External calibration would need a separate adequately justified design; ten
  lung cases do not automatically supply it.
- **Insufficient novelty:** maintain the toolkit and publish the bounded technical
  record. A manuscript is an outcome to earn, not a required label for the project.

## Relevant standards

Reviewed 10 October 2026:

- [RegUn](https://github.com/hsokooti/RegUn) predicts local registration error in
  chest CT. It is relevant prior work for the target, not the same estimator.
- [CONReg](https://doi.org/10.1007/s10278-026-01878-3), published 11 March 2026,
  combines quantile regression and conformal prediction for registration.
  Registration uncertainty and conformalization alone are not a novelty claim.
- [uniGradICON](https://github.com/uncbiag/uniGradICON) provides installation,
  executable registration commands, models and examples. Adopt its direct path
  from input to output; its registration performance does not validate TrueMargin.

## Evidence boundaries

Frozen protocols, archived results and numerical definitions remain unchanged.
The immediate external question is ranking and failure behavior. Clinical
validity, external calibration and broad population guarantees are not established.
Numerical external landmarks remain sealed: **HELD-OUT ACCESS SAFE: NO**.
Original project software is available under the [MIT License](../LICENSE).
Third-party data, model weights and software retain their own terms.

