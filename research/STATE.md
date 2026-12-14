# Research status

The controlled known-deformation study and held-out calibration study are complete; the software is maintained. An open-data real-landmark study on lung CT (POPI and Lung-DIR-QA, 35 of 36 cases scored) is complete under a pre-registered protocol; see `docs/open_lung_landmark_result.md`. A second pre-registered study with a stronger elastix backbone is complete (34 of 36 cases; `docs/open_lung_elastix_result.md`). A third, with the pretrained uniGradICON network and a trained error forest, is complete (36 of 36 cases; `docs/open_lung_learned_result.md`). No peer-reviewed publication is available.

## Research question

When does variability between image registrations contain useful information about local alignment error?

The project evaluates error ranking, failure cases and calibrated bounds separately. Success on one measure does not establish success on the others.

## Completed findings

The frozen ensemble varies Mattes-MI bins and optimizer tolerance across nine settings, with a fixed mesh and iteration limit. Earlier unsuccessful ensemble designs remain documented.

### Known-deformation study

Thirty cases across ten held-out anatomies supplied 1,500 sampled locations. The median anatomy-level Spearman association between spread and known error was 0.6840816, with an anatomy-bootstrap 95% interval of [0.3047779, 0.8283794]. All ten anatomy-level associations were positive.

The inverse-consistency comparator had a median association of 0.7203. The paired spread-minus-comparator interval was [-0.0903, 0.0736]; superiority was not established. Six of thirty case-level associations were negative. Thirty-nine points met the study's high-error, low-spread definition.

[Known-error results](../docs/hyperparameter_known_gt_result.md) · [Failure analysis](../docs/m5_informativeness_characterization.md)

### Held-out calibration

The separate study used thirty calibration and thirty evaluation anatomies, with fifteen per source in each cohort.

| Source | Nominal coverage | Observed mean anatomy-level coverage | Median anatomy radius |
| --- | ---: | ---: | ---: |
| Prostate-3T | 90% | 97.73% | 3.93 mm |
| Prostate-Diagnosis | 90% | 99.73% | 4.36 mm |

One anatomy had a 70.69 mm median radius. The 95% thresholds were infinite under the finite-sample construction. Reverse-registration failures prevented the planned full-cohort calibrated comparison with inverse-consistency error.

A later calibration-only development analysis found source-dependent effects. Its overlapping folds do not provide independent confirmation or a uniform improvement.

[Calibration results](../docs/m6_phase_b_evaluation_result.md) · [Failure diagnostics](../docs/m6_failure_diagnostics.md) · [Development analysis](../docs/m6_calibration_only_scale_validation.md)

## Where external validation stopped

A lung-CT protocol, source audit and image-only preflight were prepared. The original Learn2Reg path had unresolved landmark access/provenance; ten DIR-Lab fallback archives were subsequently inventoried with numerical landmarks sealed.

The published Case7 pilot covers two retained image-only fields. The first passed cross-host recovery. Changing tolerance produced only a microscopic field difference, while both runs reached the configured iteration cap. These checks establish recovery of the saved fields, not convergence, useful ensemble diversity or landmark accuracy. No complete external ensemble or landmark evaluation has been reported.

**Current reconciliation, 3 December 2026:** a later retained image-only pilot record is being reconciled with its original source, configuration, producer, terminal and field artifacts. Reviewing that record is distinct from independently recovering or recomputing the field bytes; this update reports neither a fresh field readback nor an external accuracy result. Recover the original artifacts before considering further execution. Earlier probe proposals do not establish that a new run is needed.

The [partial-pilot diagnostic](../docs/campaign-cache.md#outcome-blind-diagnostics-for-a-partial-pilot) requires a common producer commit as well as matching result-defining source identities. Historical members from different commits require a separately qualified comparison preserving both producers; their manifests must not be rewritten to make them pass. The nine-member aggregation requirement and frozen studies remain unchanged.

Earlier disconnected runs retain unknown terminal outcomes. Preserve their records rather than inferring completion or automatically restarting them.

[External protocol](../docs/external_lung_validation_protocol.md) · [Cross-host recovery](CASE7_CROSS_HOST_RECOVERY_2026_10_10.md) · [Retention design](DIRLAB_BOUNDED_RETENTION_DESIGN_2026_10_09.md)

## Scope and records

The work does not establish clinical usefulness, arbitrary-population coverage or external generalization. Earlier experiments using an unverified zero-displacement reference are historical context, not current ground-truth validation.

The [technical report](../docs/technical_report.md), [claims summary](CLAIMS.md) and frozen result records define the evidence. The [previous detailed execution status](https://github.com/Kushrishi/truemargin/blob/794aaaea9be60411c79dade6611a2f98201ca303/research/STATE.md) remains in repository history. Historical roadmap entries describe conditional research steps, not an active campaign.

No code, scientific protocol, numerical result or sealed landmark was changed by this presentation update.
