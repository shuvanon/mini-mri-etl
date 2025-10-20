# Mini MRI ETL Pipeline

A lightweight end-to-end demonstration of an ETL (Extract–Transform–Load) workflow for MRI DICOM images.

## Overview
This project reads MRI DICOM studies from a local folder (`data_raw/`), applies:
- **De-identification** (removes personal identifiers, private tags)
- **Preprocessing** (rescale intensities, resize to 256×256, rewrite pixel metadata)
- **Quality Control** (checks for empty or invalid images)

and then writes the cleaned files into `data_cleaned/` along with a manifest (`metadata/manifest.csv`) and logs (`logs/pipeline.log`).

### Key Features
- Fully file-based ETL pipeline (no external dependencies)
- Safe de-identification (header & private tag removal)
- Reproducible preprocessing
- Manifest CSV for auditability
- Optional `compare_dicom.py` to inspect de-identification results

---

## Installation

```bash
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
```

## Run the pipeline

Place a few DICOM studies under `data_raw/`, then execute:

```bash
python src/pipeline.py --raw data_raw --out data_cleaned
```

The output appears under `data_cleaned/<StudyUID>/<SeriesUID>/<SOPUID>.dcm`.

A manifest is created at `metadata/manifest.csv` with one row per processed DICOM.

---

## Verifying De-identification

After running the pipeline, compare any original and cleaned file using:

```bash
python compare_dicom.py "path/to/original.dcm" "path/to/cleaned.dcm"
```

You will see which DICOM tags were removed, changed, or added during the cleaning process.

---

## Example manifest output

| input | output | modality | study_date | rows | cols | qc_ok | qc_issues |
|-------|---------|-----------|-------------|-------|-------|--------|------------|
| data_raw/.../1-01.dcm | data_cleaned/.../1.2.3...dcm | MR | 20110707 | 256 | 256 | TRUE | |

---

## Folder Layout

```
mini-mri-etl/
├─ src/
│   ├─ pipeline.py
│   ├─ deid.py
│   ├─ preprocess.py
│   ├─ qc.py
│   └─ compare_dicom.py
│
├─ data_raw/                # input DICOM studies (original)
├─ data_cleaned/            # cleaned DICOMs organised by Study/Series/SOP UID
│
├─ metadata/
│   └─ manifest.csv         # audit trail of all processed files
│
├─ logs/
│   └─ pipeline.log         # runtime log of ETL execution
│
├─ requirements.txt
├─ README.md
└─ LICENSE 

```

---

## Data Source

This project uses sample data from  
**The Cancer Imaging Archive (TCIA)** — *Prostate MR Image Database (PROSTATEx)*.

Dataset reference:  
> Litjens G, et al. “ProstateX Challenge data.” The Cancer Imaging Archive (TCIA) (2017).  
> DOI: [10.7937/K9TCIA.2017.MURS5CL](https://doi.org/10.7937/K9TCIA.2017.MURS5CL)

All images are used strictly for **research and educational demonstration** purposes.

---

## License

MIT License. Use and modify freely for educational or demonstration purposes.
