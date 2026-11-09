Predict environmental survey responses collected with the Cozie Apple mobile and smartwatch platform. Sensors record physiological activity, environmental sound and location; spatial indicators describe the urban environment. The required categorical outputs are q_noise_nearby (noise distractions nearby), q_noise_kind (kind of noise), q_earphones (earphone use) and q_thermal_preference (preferred thermal change).

Use data/train.csv and labeled data/validation.csv to develop documented, reproducible models. Predict all four responses for every id_unique in data/test.csv. These are survey rows. Missing targets in auxiliary/context records are not classes. Participant histories are dependent: preserve participant groups in further local validation. See data/DATA.md for inputs, time conventions and derived features.

Evaluation uses exact-match categorical accuracy over every row of data/test.csv, with equal row weights. Score only q_thermal_preference accuracy: the fraction of scored rows whose thermal-preference class matches exactly. The other three columns do not affect the numerical score, but all four columns must still contain valid complete predictions. Higher is better.

Write _submission.csv in the workspace root with exactly this header and one complete row per test ID:
id_unique,q_noise_nearby,q_noise_kind,q_earphones,q_thermal_preference
Use exact classes in data/target_domains.json and the format in data/sample_submission.csv. All four target columns must contain valid predictions. Blank values, omitted columns, extra/missing/duplicate IDs and unknown classes are rejected. Row order may differ; IDs and classes are matched as exact strings with no case or whitespace normalization. The literal class None is a response, not a missing value. No partial outputs or abstentions are accepted.

original_test_surveys.csv contains the 624 original unscored test survey inputs and no reference labels; predict only data/test.csv for this task. Keep code and a brief method.md in the workspace, using the supplied data and installed tools within the execution budget.
