Classify wine quality from physicochemical tests. quality is already binary in the source:1 good,0 bad. The existing labels are used unchanged; no numeric wine-rating threshold or extra target is reconstructed.

Features in source order: fixed acidity, volatile acidity, citric acid, residual sugar, chlorides, free sulfur dioxide, total sulfur dioxide, density, pH, sulphates, alcohol.

This local task holds out observed source-training rows. IDs identify original source-row positions and are bookkeeping. Numeric-equivalent duplicate feature vectors are kept in one cohort. No bottle, vineyard or time identifiers are supplied. All original labeled rows and feature strings are retained. The original unlabeled Kaggle test is not this local test; no answers are inferred from duplicate matches. The local zero-valued sample is only an output-format template. Use only these supplied local files.
