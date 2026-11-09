This local task uses unchanged labeled records from the source train.csv. Status is the actual binary target (1=profitable, 0=not profitable); the original documentation also calls it Category or TARGET. Source training has no id, so trainrow_XXXXX identifies its zero-based row. IDs are bookkeeping. All feature strings and labels are retained without imputation or resampling. Type_Network is categorical. Numeric columns may need preprocessing fitted on training only.

Local test.csv holds out labeled source-training records. Feature-identical records stay together. No timestamps or event identifiers are available, so independence of related trades cannot be verified. The original 299 unlabeled test rows have no recovered answers and are not this local test. The original submission.csv is an all-one formatting template, not a label source. Both supplied template filenames contain the local test IDs and all-one placeholder probabilities. Use _submission.csv for your predictions. No original test targets or hidden Kaggle partition are reconstructed.

The source feature explanation follows, with file and target names aligned to the supplied files:
### What files do I need?  
## Files

*   **train.csv** - the training set
*   **test.csv** - the test set
*   **submission.csv** (also sample_submission.csv) - a sample submission file in the correct format *(placeholder values, not labels)*

### What am I predicting?  
You are predicting the status of the arbitration deal, presented by the **Status column**

## Columns

*   `Type` - this is already a coded translation from one exchange to another, in fact represents their names, only in such an impersonal form, to which the codes are assigned;
*   `A_Depth, B_Depth` -  reflect the depth of the market for this stock at the broker;
*   `A_Volativity...` - reflects the volatility of the market for this stock at the broker;
*   `RSI, schol` -   these are the RSI and scholastic oscillator technical analysis indicators;
- Others - clear from the name.

## Some columns values ratio and their meaning:
*   `A_schol_K_5m, A_schol_K_1m, B_schol_K_5m, B_schol_K_1m` -  0-100; 
it is the Stochastic Oscillator, a technical analysis tool used to measure the momentum of an asset's price.
if number is less than 20, it means asset is oversold, 
if number is between 20 and 80, it means asset is trading in a normal range;
if number is more than 80, it means asset is overbought.
*   `A_RSI_5m, A_RSI_1m, B_RSI_5m, B_RSI_1m` - 0-100; 
RSI stands for Relative Strength Index, which is another popular technical analysis indicator used to measure the strength of an asset's price action. 
If number is less than 30, it means asset is oversold;
If number is more than 70, it means asset is overbought .
When the RSI is overbought, it suggests that the asset may be due for a price correction or pullback, while oversold readings suggest that the asset may be undervalued and could be due for a price increase
*   `A_Depth, B_Depth` -  calculated as the total bid volume divided by the total ask volume. This can be interpreted as the level of market liquidity, with higher values indicating that there is more liquidity available;
*   `A_Spread_Total, B_Spread_Total` -  measures the difference between the highest bid and lowest ask prices, as a percentage of the ask price. This can be interpreted as the cost of trading, with higher values indicating that there is a higher cost to buy or sell an asset;
*   `A_Spread_Peaks, B_Spread_Peaks` -  measures the spread between the highest bid and lowest ask prices in terms of the lowest ask price. This can be interpreted as the impact of trading, with higher values indicating that the market is more volatile and that there is a higher cost to trade due to market fluctuations.;
*   `A_Ask_Volume_Ratio, B_Ask_Volume_Ratio` -  the ratio of total ask volume to the total volume for a given financial asset or instrument at a particular point in time. It represents the proportion of the total trading activity that is driven by buyers who are willing to buy at the ask price. A high A_Ask_Volume_Ratio indicates that there is a relatively large amount of trading activity being driven by buyers who are willing to buy at the ask price, while a low A_Ask_Volume_Ratio indicates that there is more trading activity being driven by buyers who are willing to buy at lower prices (i.e., at the bid price or below).

Actual feature names in source order:
Start profit, Initial USDT balance, Profit to balance, A_Volume_24h_USDT, A_Spread_Peaks, A_Spread_Total, A_Ask_Volume_Ratio, A_Depth, A_Volatility-ATR_5m, A_Volatility-ATR_1m, A_RSI_5m, A_RSI_1m, A_schol_K_5m, A_schol_K_1m, B_Volume_24h_USDT, B_Spread_Peaks, B_Spread_Total, B_Ask_Volume_Ratio, B_Depth, B_Volatility_ATR_5m, B_Volatility_ATR_1m, B_RSI_5m, B_RSI_1m, B_schol_K_5m, B_schol_K_1m, Balance_max_profit, Type_Network
