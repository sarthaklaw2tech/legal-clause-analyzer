# Legal Clause Analyzer v2 — Indian Contract Act Edition

A Python tool that analyzes real sections of the Indian 
Contract Act, 1872, automatically classifying clause types 
and scoring legal risk using NLP-based pattern recognition.

## Built By
Sarthak Sharma | Law Graduate → Data Science & AI

## What This Does
- Extracts text directly from the Indian Contract Act PDF
- Classifies 18 real legal sections into 16 clause categories
  (Coercion, Fraud, Indemnity, Guarantee, Bailment, Agency, etc.)
- Assigns a risk score (1-10) to each section based on 
  legal risk factors
- Generates a professional two-panel risk dashboard
- Exports full analysis to CSV

## Why I Built This
As a law graduate transitioning into Data Science and AI, 
I wanted to combine real legal domain knowledge with NLP 
and data analysis — moving beyond toy datasets to work with 
actual statutory text. This tool demonstrates how legal 
expertise can directly inform risk-scoring logic that a 
pure engineer wouldn't know to build.

## Key Results
- 55.6% of analyzed sections flagged High Risk 
  (Coercion, Fraud, Undue Influence, Void agreements)
- 33.3% flagged Medium Risk (Breach, Penalty, Indemnity)
- 11.1% flagged Low/Minimal Risk

## Tools Used
- Python 3.9
- PyPDF2 (PDF text extraction)
- Pandas (data structuring)
- Matplotlib (visualization)
- Custom NLP-style risk classification logic

## Project Structure
- notebooks/ — Full Jupyter notebook with all analysis
- data/ — Source PDF, output CSV, and dashboard image

## How to Run It
1. Clone this repository
2. Install requirements: pandas, matplotlib, PyPDF2
3. Open notebooks/clause_analyzer.ipynb
4. Run all cells

## Risk Analysis Dashboard

![Risk Analysis Dashboard](data/risk_analysis_dashboard.png)
