# Data Description

## Overview

This dataset contains flight booking options for business travelers along with user preferences and company policies. The task is to predict user flight selection preferences.

## Data Structure

The dataset is organized around flight search sessions, where each session (identified by `ranker_id`) contains multiple flight options that users can choose from.


**Main Data**
- 'train.parquet' - train data
- 'test.parquet' - test data
- 'sample_submission.parquet' - submission example

**JSONs Raw Additional Data**
- 'jsons_raw.tar.kaggle'* - Archived raw data in JSONs files (150K files, ~50gb). To use the file as a regular .gz archive you should manually change extension to '.gz'. Example jsons_raw.tar.**kaggle** -> jsons_raw.tar.**gz**
- 'jsons_structure.md' - JSONs raw data structure description

## Column Descriptions

### Identifiers and Metadata

- `Id` - Unique identifier for each flight option
- `ranker_id` - Group identifier for each search session (key grouping variable for ranking)
- `profileId` - User identifier
- `companyID` - Company identifier

### User Information

- `sex` - User gender
- `nationality` - User nationality/citizenship
- `frequentFlyer` - Frequent flyer program status
- `isVip` - VIP status indicator
- `bySelf` - Whether user books flights independently
- `isAccess3D` - Binary marker for internal feature

### Company Information

- `corporateTariffCode` - Corporate tariff code for business travel policies

### Search and Route Information

- `searchRoute` - Flight route: single direction without "/" or round trip with "/"
- `requestDate` - Date and time when search was performed

### Pricing Information

- `totalPrice` - Total ticket price
- `taxes` - Taxes and fees component

### Flight Timing and Duration

- `legs0_departureAt` - Departure time for outbound flight
- `legs0_arrivalAt` - Arrival time for outbound flight  
- `legs0_duration` - Duration of outbound flight
- `legs1_departureAt` - Departure time for return flight
- `legs1_arrivalAt` - Arrival time for return flight
- `legs1_duration` - Duration of return flight

### Flight Segments

Each flight leg (legs0/legs1) can consist of multiple segments (segments0-3) when there are connections. Each segment contains:

#### Geography and Route
- `legs*_segments*_departureFrom_airport_iata` - Departure airport code
- `legs*_segments*_arrivalTo_airport_iata` - Arrival airport code  
- `legs*_segments*_arrivalTo_airport_city_iata` - Arrival city code

#### Airline and Flight Details
- `legs*_segments*_marketingCarrier_code` - Marketing airline code
- `legs*_segments*_operatingCarrier_code` - Operating airline code (actual carrier)
- `legs*_segments*_aircraft_code` - Aircraft type code
- `legs*_segments*_flightNumber` - Flight number
- `legs*_segments*_duration` - Segment duration

#### Service Characteristics
- `legs*_segments*_baggageAllowance_quantity` - Baggage allowance: small numbers indicate piece count, large numbers indicate weight in kg
- `legs*_segments*_baggageAllowance_weightMeasurementType` - Type of baggage measurement
- `legs*_segments*_cabinClass` - Service class: 1.0 = economy, 2.0 = business, 4.0 = premium
- `legs*_segments*_seatsAvailable` - Number of available seats

### Cancellation and Exchange Rules

#### Rule 0 (Cancellation)
- `miniRules0_monetaryAmount` - Monetary penalty for cancellation
- `miniRules0_percentage` - Percentage penalty for cancellation
- `miniRules0_statusInfos` - Cancellation rule status (0 = no cancellation allowed)

#### Rule 1 (Exchange)
- `miniRules1_monetaryAmount` - Monetary penalty for exchange
- `miniRules1_percentage` - Percentage penalty for exchange
- `miniRules1_statusInfos` - Exchange rule status

### Pricing Policy Information

- `pricingInfo_isAccessTP` - Compliance with corporate Travel Policy
- `pricingInfo_passengerCount` - Number of passengers

### Target Variable

- `selected` - In training data: binary variable (0 = not selected, 1 = selected). In submission: ranks within ranker_id groups

## Important Notes

- Each `ranker_id` group represents one search session with multiple flight options
- In training data, exactly one flight option per `ranker_id` has `selected = 1`
- The prediction task requires ranking flight options within each search session
- Segment numbering goes from 0 to 3, with segment 0 always present and higher numbers representing additional connections

### JSONs Raw Data Archive

The competition includes a json_raw_tar.gz archive containing the original raw data from which the train and test datasets were extracted. This archive contains **150,770 JSON files**, where **each filename corresponds to a ranker_id group**. Participants are allowed to use this raw data for feature enrichment and engineering, but it is not obligatory and only an option. 

Warning: The uncompressed archive requires more than **50GB** of disk space.

- 'jsons_raw.tar.kaggle'* - Compressed JSONs raw data  (150K files, ~50gb). To use the file as a regular .gz archive you should manually change extension to '.gz'. Example jsons_raw.tar.**kaggle** -> jsons_raw.tar.**gz**
- 'jsons_structure.md' - JSONs raw data structure description

-------------------

## Submission Format

### Training Data Target
In the training data, the `selected` column is **binary**:
- `1` = This flight was chosen by the traveler
- `0` = This flight was not chosen

**Important:** There is exactly one row with `selected=1` per user search request (`ranker_id`). Each row within a `ranker_id` group represents a different flight option returned by the search system for that specific route and date.

**Training data example:**
```
Id,ranker_id,selected
100,abc123,0     # Flight option 1 - not chosen
101,abc123,0     # Flight option 2 - not chosen  
102,abc123,1,    # Flight option 3 - SELECTED by user
103,abc123,0     # Flight option 4 - not chosen
```

### Submission Format
Your submission must contain **ranks** (not probabilities) for each flight option:

```
Id,ranker_id,selected
100,abc123,4
101,abc123,2
102,abc123,1
103,abc123,3
```

Where:
- `Id` matches the row identifier from the test set
- `ranker_id` is the search session identifier (same as in test.csv)
- `selected` is the **rank** you assign (1 = best option, 2 = second best, etc.)

**Important:** Maintain the exact same row order as in `test.csv`

In this example, your model predicts that:
- Row 102 (Id=102) is the best option → Rank 1
- Row 101 (Id=101) is second best → Rank 2  
- Row 103 (Id=103) is third best → Rank 3
- Row 100 (Id=100) is the worst option → Rank 4


## Submission Requirements

1. **Preserve row order:** Maintain the exact same row order as in `test.csv`
2. **Complete rankings:** For each user search request, you must rank ALL flight options returned by the search system
3. **Valid permutation:** Ranks within each `ranker_id` must be a valid permutation (1, 2, 3, ..., N) where N is the number of rows in that group
4. **No duplicate ranks:** Each row within a `ranker_id` group must have a unique rank
5. **Integer values:** All ranks must be integers ≥ 1

### Example for one user search request:
```
Training data shows:
ranker_id: abc123 → Row 102 was chosen (selected=1)

Your submission:
ranker_id: abc123
├── Row 100 → Rank 4 (worst option)
├── Row 101 → Rank 2 (second best)
├── Row 102 → Rank 1 (best - correctly predicted!)
└── Row 103 → Rank 3 (third best)

```

## Validation

Your submission will be validated for:
- Correct number of rows
- Integer rank values
- Valid rank permutations within each group
- No duplicate ranks per search session
- Basic anti-cheating measures

**Note:** The evaluation system expects you to transform your model's output (scores/probabilities) into ranks before submission. Higher model scores should correspond to lower rank numbers (1 = best).