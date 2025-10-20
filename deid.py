import pydicom

REMOVE_TAGS_HEX = [
    (0x0010, 0x0010),  # PatientName
    (0x0010, 0x0020),  # PatientID
    (0x0010, 0x0030),  # PatientBirthDate
    (0x0008, 0x0050),  # AccessionNumber
    (0x0008, 0x0080),  # InstitutionName
    (0x0008, 0x0090),  # ReferringPhysicianName
    (0x0010, 0x1000),  # OtherPatientIDs
    (0x0010, 0x1001),  # OtherPatientNames
]

def deidentify(ds: pydicom.Dataset) -> pydicom.Dataset:
    ds.PatientIdentityRemoved = "YES"
    ds.DeidentificationMethod = "Basic header PHI removal; private tag drop"

    for tag in REMOVE_TAGS_HEX:
        if tag in ds:
            del ds[tag]

    ds.remove_private_tags()

    return ds
