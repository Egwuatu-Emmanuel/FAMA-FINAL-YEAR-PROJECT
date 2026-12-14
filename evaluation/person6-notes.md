# Person 6 - Evaluation notes
D01 - harvest-labels
D02 - harvest-labels
D03 - rainfall-log
D04 - rainfall-log
D05 - seed-inventory
D06 - equipment-loans
D07 - visitor-register
D08 - delivery-receipts
D09 - no match
D10 - no match

## Comparison with system (offline check)
- Cases where my answer matched the system: 8 of 10
- Cases where I differed: D09 & D10
- Python version used: 3.13
- Note: practice check only (fictional data, 10 cases)

## Day 1 correction (Day 2 reconciliation)
- Supported questions (an expected passage exists): 8 of 10 (D01-D08). The system found the expected section for all 8 in the top five.
- Unsupported questions (the notebook has no answer): 2 of 10 (D09, D10). The expected result is no match, and the system also found nothing, so both are correct no-matches.
- Tests passed: 10 of 10 (8 supported hits + 2 correct no-matches).
- Why my earlier notes said 8 matches: I counted only the questions that have supporting passages. D09 and D10 are not matches by design; they are correct no-match results.
- The original handoff (evaluation/day1/handoff-person6.txt) is unchanged and stays as the record of Day 1.

## Day 2 independent findings (IITA 2020 maize guide, Emmanuel's copy)
R01 - page 14 - "silk has turned brown" (50-70 days after planting)
R02 - page 14 - "harvest as soon as the grain is dry enough" (80-110 days after planting)
R03 - page 2 - "optimal temperature appears to be around 18 °C"
R04 - page 2 - "480-880 mm of well distributed rainfall is adequate for maize"
R05 - no match
R06 - no match
R07 - page 1 - "aims to assist extension personnel and smallholder farmers"
R08 - page 16 - "major storage pests of maize are grain weevils"
R09 - page 14 - "in the humid zones, the crop can be dried in a traditional ventilated granary"
R10 - no match

Checks still to confirm: page numbers are the printed numbers, not the PDF viewer's.