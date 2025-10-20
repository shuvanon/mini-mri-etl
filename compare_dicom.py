import sys
import pydicom

IGNORE_TAGS = {(0x7FE0, 0x0010)}  # pixel data

def tag_key(elem):
    return (elem.tag.group, elem.tag.element)

def make_map(ds):
    mapping = {}
    for elem in ds.iterall():
        if tag_key(elem) in IGNORE_TAGS:
            continue
        val = str(elem.value)
        if len(val) > 100:
            val = val[:97] + "..."
        mapping[tag_key(elem)] = val
    return mapping

def main(orig_path, clean_path):
    orig = pydicom.dcmread(orig_path, force=True)
    clean = pydicom.dcmread(clean_path, force=True)

    m1, m2 = make_map(orig), make_map(clean)

    removed = [t for t in m1 if t not in m2]
    added = [t for t in m2 if t not in m1]
    changed = [t for t in m1 if t in m2 and m1[t] != m2[t]]

    def fmt(t): return f"({t[0]:04X},{t[1]:04X})"

    print("\n=== Removed Tags ===")
    for t in removed:
        print(f" - {fmt(t)} : {m1[t]}")

    print("\n=== Added Tags ===")
    for t in added:
        print(f" + {fmt(t)} : {m2[t]}")

    print("\n=== Changed Tags ===")
    for t in changed:
        print(f" * {fmt(t)}")
        print(f"    before: {m1[t]}")
        print(f"    after : {m2[t]}")

    print("\n=== De-ID Flags ===")
    print(" PatientIdentityRemoved :", getattr(clean, 'PatientIdentityRemoved', '(missing)'))
    print(" DeidentificationMethod :", getattr(clean, 'DeidentificationMethod', '(missing)'))

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python compare_dicom.py original.dcm cleaned.dcm")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
