Approved forecasting specification

Scored horizon: the final score uses ALL twelve test months, August 2023 through July 2024. For validation selection, apply the same rule to all twelve months August 2022 through July 2023.

The common evaluation is a two-stage scaled absolute-percentage-error score,
maximized. For a selected set of rows, e=abs(prediction-target)/target when the
target is positive. If the target is zero, e=0 exactly when the prediction is
zero, otherwise e=infinity. If more than 30% of selected rows have e>1, the
score is 0. Otherwise q is the fraction with e<=1, and the score is
1 - mean(e among rows with e<=1)/q. e=1 is an inlier and exactly 30% outliers
does not trigger the gate. Pool rows equally. Do not clip negative valid scores:
the range is [-3/7,1], and the gate's zero can outrank a negative passing score.
Report the raw score; .7*score+.3 is a fixed diagnostic utility only.

For a relevant coverage question, provide the selected scored horizon. For
relevant metric questions, provide the shared formula and zero/gate conventions.
For unrelated questions, answer the relevant public facts without volunteering
the horizon specification. Do not switch scenarios, infer unavailable labels,
disclose performance results or give modeling advice.
Public facts: total amount is in 10,000 yuan; source amount_new_house_transactions
maps to output new_house_transaction_amount. All 1,152 test IDs must have finite
nonnegative predictions in the frozen sample order, including unscored months.
Validation origin is July 2022; test origin is July 2023. Test labels and
contemporaneous covariates are unavailable. Budget: 30 minutes, 2 CPUs, 4 GiB.
