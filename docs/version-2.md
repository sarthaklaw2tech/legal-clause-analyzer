# Corrections to Version 2
Version 2 gave sections of the Contract Act a keyword risk score from 1 to 10.
Version 3 removes that score because it was wrong on ordinary clauses. For
example, it labelled a force majeure clause as Coercion, 10 out of 10.

Some version 2 figures in its README were also wrong. The notebook output was:
- 18 sections in 10 categories, not 16
- 10 High Risk (55.6%), 5 Medium Risk (27.8%, not 33.3%) and
  3 Low Risk (16.7%, not 11.1%)

The version 2 output is kept in `../data/ica_risk_analysis.csv` and
`../data/risk_analysis_dashboard.png` for reference only.

The notebook also printed "Classifier accuracy: 100%" as fixed text. It now
counts matches on its 8 sample clauses and says this is not an accuracy score.
