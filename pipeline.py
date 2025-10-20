import argparse, csv, logging
from pathlib import Path
import pydicom
from deid import deidentify
from preprocess import preprocess
from qc import basic_qc

def parse_args():
    ap = argparse.ArgumentParser(description="Mini MRI ETL: FS → de-ID → preprocess → QC → save")
    ap.add_argument("--raw", type=Path, default=Path("data_raw"), help="input folder with .dcm")
    ap.add_argument("--out", type=Path, default=Path("data_cleaned"), help="output folder")
    ap.add_argument("--manifest", type=Path, default=Path("metadata/manifest.csv"))
    ap.add_argument("--logfile", type=Path, default=Path("logs/pipeline.log"))
    return ap.parse_args()

def main():
    args = parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.logfile.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=args.logfile, level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")

    files = list(args.raw.rglob("*.dcm"))
    logging.info(f"Found {len(files)} DICOM files under {args.raw}")

    with args.manifest.open("w", newline="") as fcsv:
        writer = csv.DictWriter(
            fcsv,
            fieldnames=["input","output","modality","study_date","rows","cols","qc_ok","qc_issues"]
        )
        writer.writeheader()

        for i, f in enumerate(files, 1):
            try:
                ds = pydicom.dcmread(str(f), force=True)

                # Transform
                ds = deidentify(ds)
                ds = preprocess(ds)
                qc = basic_qc(ds)

                # Non-PHI output layout
                mod = getattr(ds, "Modality", "UNK") or "UNK"
                date = getattr(ds, "StudyDate", "NA") or "NA"
                
                study_uid = getattr(ds, "StudyInstanceUID", "UNKNOWN_STUDY")
                series_uid = getattr(ds, "SeriesInstanceUID", "UNKNOWN_SERIES")
                sop_uid = getattr(ds, "SOPInstanceUID", f"{i:06d}")

                out_path = args.out / study_uid / series_uid / f"{sop_uid}.dcm"
                out_path.parent.mkdir(parents=True, exist_ok=True)
                ds.save_as(str(out_path))

                writer.writerow({
                    "input": str(f),
                    "output": str(out_path),
                    "modality": mod,
                    "study_date": date,
                    "rows": getattr(ds, "Rows", ""),
                    "cols": getattr(ds, "Columns", ""),
                    "qc_ok": qc["ok"],
                    "qc_issues": "|".join(qc["issues"])
                })

                if i % 25 == 0: logging.info(f"Processed {i} files")
            except Exception as e:
                logging.exception(f"Failed on {f}: {e}")

    logging.info("Done.")

if __name__ == "__main__":
    main()
