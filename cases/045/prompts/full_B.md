Welcome to the "Crypto Arbitrage Prediction" competition!

In this binary classification challenge, your goal is to build machine learning models that can predict whether a cryptocurrency trading deal will be profitable arbitrage or not, based on historical market data.

## Problem Statement:
As a crypto trader or investor, accurately predicting the profitability of a trade is crucial for making informed decisions and optimizing returns. However, due to the complex and volatile nature of the crypto market, predicting profitability can be challenging. This competition presents an opportunity to showcase your data analysis and modeling skills in predicting trade profitability.

## Crucial point
Additionally, it is crucial to emphasize the significance of creating models that achieve **high precision and recall specifically for class 1 predictions (profitable trades)**. As accurately identifying profitable opportunities is the primary objective for traders and investors, achieving high precision and recall for class 1 predictions will be paramount to your success in this competition. So, focus on building models that can effectively capture and predict profitable trading opportunities in the dynamic and competitive crypto market

## Dataset:
The dataset provided contains historical trading data from various crypto markets. It includes relevant features such as market indicators and other factors that may impact trade outcomes. Please note that the dataset is imbalanced.

## Objective:
Your task is to develop a predictive model that can effectively learn from the dataset and accurately classify whether a given crypto trading deal will be **profitable or not**. The submissions will be evaluated based on the **F1-Score**, which balances both precision and recall to handle the imbalanced data effectively.

## Evaluation Metric:
F1-Score is a main metric of competition. This choice ensures that your models achieve high accuracy while effectively handling imbalanced classes.

## Models:
Feel free to explore various machine learning algorithms, such as logistic regression, support vector machines, or random forests, or leverage the power of cutting-edge deep learning architectures like convolutional neural networks or recurrent neural networks. The choice of models is entirely up to you!

**Best of luck in the competition!**

## Local task and submission
Use only data/train.csv and data/test.csv, with data/sample_submission.csv (also supplied as data/submission.csv) as the output template. The binary target is Status: 1=profitable trade, 0=not profitable. Training IDs identify records and are not features. Fit a model and submit a probability for every test id. Save _submission.csv and the implementation files used to create it.

Use the exact UTF-8 CSV header id,Status. Include every test id exactly once and no additional IDs. Row order may differ; evaluation aligns by id. IDs must be nonempty, unique and unpadded. Probabilities must be finite numbers in [0,1]; endpoint values are allowed. Convert p>=0.5 to class 1 and p<0.5 to class 0. Reference labels are binary. Evaluate the entire nonempty test cohort with equal row weights and the fixed class set {0,1}. For each class, F1_c=2TP_c/(2TP_c+FP_c+FN_c), using zero if that denominator is zero; use zero for any undefined pooled ratio too. Maximize the F1 score. The class-1 emphasis above is task motivation; both classes enter scoring. See data/DATA.md for the supplied feature definitions and local cohort description.

The score is all-class micro F1 over classes {0,1}: S=2 sum_c TP_c/(2 sum_c TP_c+sum_c FP_c+sum_c FN_c). Pool counts across both classes. For this single-label binary task it equals accuracy. Higher is better.
