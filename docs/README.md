# Documents

Start with the [technical report](technical_report.md) for the two controlled prostate studies and the [lung landmark result](open_lung_landmark_result.md) for the real-landmark study. Protocols were frozen before each outcome was computed; amendments are kept next to the protocol they change.

## Using the code

- [Reproduction](reproduction.md): install, data sources and commands
- [Architecture](architecture.md)
- [Saving one completed registration](registration-member-storage.md) and [campaign cache recovery](campaign-cache.md)

## Results

| Question | Result | Protocol |
| --- | --- | --- |
| Does disagreement rank known error? (M4) | [Result](hyperparameter_known_gt_result.md) | [Protocol](hyperparameter_known_gt_protocol.md), [amendment 1](hyperparameter_known_gt_protocol_amendment_1.md), [amendment 2](hyperparameter_known_gt_protocol_amendment_2.md), [comparators](hyperparameter_known_gt_comparator_protocol.md) |
| Where does ranking fail? (M5) | [Characterization](m5_informativeness_characterization.md) | Uses the M4 outputs |
| Can disagreement give an error radius? (M6) | [Calibration](m6_phase_a_calibration_result.md), [held-out evaluation](m6_phase_b_evaluation_result.md), [why the radii are wide](m6_failure_diagnostics.md) | [Protocol](m6_calibration_protocol.md), [amendment 1](m6_calibration_protocol_amendment_1.md), [transport amendment 2](m6_phase_a_transport_amendment_2.md) |
| Does it hold on real lung landmarks? | [Result](open_lung_landmark_result.md) | [Protocol](open_lung_landmark_protocol.md) |
| Does a stronger registration change that? | [Result](open_lung_elastix_result.md) | [Protocol](open_lung_elastix_protocol.md) |
| With an AI registration or a trained error model? | [Result](open_lung_learned_result.md) | [Protocol](open_lung_learned_protocol.md) |
| Can abdomen and liver be registered well enough to test this on small errors? | [Step 1 result](abdomen_good_step1_result.md): liver yes, abdomen no. [Step 2 result](abdomen_good_step2_result.md): on liver the ranking holds. [Second abdomen method](abdomen_second_family_result.md): better, not yet good. [Held-out abdomen](abdomen_heldout_result.md): the ranking holds, with limits | [Protocol](abdomen_good_registration_protocol.md), [second method](abdomen_second_family_plan.md), [held-out plan](abdomen_heldout_plan.md) |
| Scored like the 2026 closed-form predictor? | [Result](open_lung_calibration_result.md) | Exploratory; not pre-specified |
| Post-hoc ranking curves | [Analysis](post_hoc_ranking_metrics.md) | Chosen after results; not pre-specified |
| What do the results add? | [Contribution review](m4_m6_contribution_review.md) | |

## Earlier design steps

These records show how the final ensemble was chosen. Each failed or passed a gate before the main studies began.

- Ensemble design: [baseline](ensemble_baseline_protocol.md) and [gate A](ensemble_gate_a_result.md); [initialization ensemble](initialization_ensemble_protocol.md) and [result](initialization_ensemble_result.md); [hyperparameter ensemble](hyperparameter_ensemble_protocol.md) and [result](hyperparameter_ensemble_result.md); [convergence](registration_convergence_protocol.md) and [result](registration_convergence_result.md)
- M4 execution: [execution control](hyperparameter_known_gt_execution_control.md) and [amendment 1](hyperparameter_known_gt_execution_control_amendment_1.md)
- M6 preparation: [feasibility](m6_calibration_feasibility.md), [geometry eligibility](m6_geometry_eligibility_protocol.md), [input identity failure](m6_phase_a_input_identity_failure.md), [input recovery](m6_phase_a_input_recovery.md), [staged inputs](m6_phase_a_staged_inputs.md), [Phase B execution](m6_phase_b_execution.md), [scale development](m6_scale_development.md), [calibration-only scale validation](m6_calibration_only_scale_validation.md)
- Earlier lung-CT work (DIR-Lab, not finished): [validation protocol](external_lung_validation_protocol.md), [training preflight](external_lung_training_preflight.md), [archive preflight](external_preflight_2026_10.md), [landmark access](landmark_access_audit_2026_10.md), [prior work boundary](external_prior_work_2026_10.md)
- Pre-outcome records: [manuscript draft](manuscript_pre_outcome_2026_10.md), [analysis validation](preoutcome_analysis_validation_2026_10.md)
