from pathlib import Path
import numpy as np
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid

OUT_DIR = Path("data/sample_patient")
OUT_DIR.mkdir(parents=True, exist_ok=True)

STUDY_UID = generate_uid()
FOR_UID = generate_uid()
PLAN_UID = generate_uid()


def _base_ds(sop_class_uid: str, modality: str, sop_uid: str | None = None) -> Dataset:
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = sop_class_uid
    meta.MediaStorageSOPInstanceUID = sop_uid or generate_uid()
    meta.TransferSyntaxUID = ExplicitVRLittleEndian

    ds = Dataset()
    ds.file_meta = meta
    ds.SOPClassUID = sop_class_uid
    ds.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
    ds.StudyInstanceUID = STUDY_UID
    ds.SeriesInstanceUID = generate_uid()
    ds.FrameOfReferenceUID = FOR_UID
    ds.Modality = modality
    ds.PatientName = "ANON^SYNTHETIC"
    ds.PatientID = "SYNTH001"
    ds.StudyDescription = "Lung SBRT QA Synthetic"
    return ds


def create_rtstruct() -> Path:
    ds = _base_ds("1.2.840.10008.5.1.4.1.1.481.3", "RTSTRUCT")
    ds.StructureSetLabel = "RTOG0813_TEST"

    ref_for = Dataset()
    ref_for.FrameOfReferenceUID = FOR_UID
    ds.ReferencedFrameOfReferenceSequence = [ref_for]

    rois = [
        (1, "PTV", [10.0, 10.0, 30.0, 10.0, 30.0, 30.0, 10.0, 30.0]),
        (2, "SpinalCord", [45.0, 45.0, 55.0, 45.0, 55.0, 55.0, 45.0, 55.0]),
        (3, "Lung_Total", [0.0, 0.0, 60.0, 0.0, 60.0, 60.0, 0.0, 60.0]),
        (4, "Paru_Kiri", [35.0, 0.0, 60.0, 0.0, 60.0, 60.0, 35.0, 60.0]),
    ]

    ds.StructureSetROISequence = []
    ds.ROIContourSequence = []

    for num, name, xy in rois:
        roi = Dataset()
        roi.ROINumber = num
        roi.ReferencedFrameOfReferenceUID = FOR_UID
        roi.ROIName = name
        roi.ROIGenerationAlgorithm = "MANUAL"
        ds.StructureSetROISequence.append(roi)

        rc = Dataset()
        rc.ReferencedROINumber = num
        rc.ROIDisplayColor = [255, 0, 0]
        rc.ContourSequence = []
        for z in [3.0, 6.0, 9.0, 12.0, 15.0]:
            c = Dataset()
            c.ContourGeometricType = "CLOSED_PLANAR"
            c.NumberOfContourPoints = 4
            c.ContourData = [
                xy[0], xy[1], z,
                xy[2], xy[3], z,
                xy[4], xy[5], z,
                xy[6], xy[7], z,
            ]
            rc.ContourSequence.append(c)
        ds.ROIContourSequence.append(rc)

    path = OUT_DIR / "RTSTRUCT.dcm"
    ds.save_as(path, write_like_original=False)
    return path


def create_rtplan() -> Path:
    ds = _base_ds("1.2.840.10008.5.1.4.1.1.481.5", "RTPLAN", sop_uid=PLAN_UID)
    ds.RTPlanLabel = "SBRT_LUNG_50GY"
    ds.RTPlanGeometry = "PATIENT"

    fg = Dataset()
    fg.FractionGroupNumber = 1
    fg.NumberOfFractionsPlanned = 5
    fg.NumberOfBeams = 1
    ds.FractionGroupSequence = [fg]

    beam = Dataset()
    beam.BeamNumber = 1
    beam.BeamName = "VMAT_ARC1"
    beam.BeamType = "DYNAMIC"
    beam.RadiationType = "PHOTON"
    ds.BeamSequence = [beam]

    path = OUT_DIR / "RTPLAN.dcm"
    ds.save_as(path, write_like_original=False)
    return path


def create_rtdose() -> Path:
    ds = _base_ds("1.2.840.10008.5.1.4.1.1.481.2", "RTDOSE")
    ds.Rows = 32
    ds.Columns = 32
    ds.NumberOfFrames = 10
    ds.PixelSpacing = [2.5, 2.5]
    ds.ImagePositionPatient = [-10.0, -10.0, 0.0]
    ds.ImageOrientationPatient = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0]
    ds.GridFrameOffsetVector = [float(i * 3.0) for i in range(10)]
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = 16
    ds.BitsStored = 16
    ds.HighBit = 15
    ds.PixelRepresentation = 0
    ds.DoseUnits = "GY"
    ds.DoseType = "PHYSICAL"
    ds.DoseSummationType = "PLAN"
    ds.DoseGridScaling = 0.001

    ref_plan = Dataset()
    ref_plan.ReferencedSOPClassUID = "1.2.840.10008.5.1.4.1.1.481.5"
    ref_plan.ReferencedSOPInstanceUID = PLAN_UID
    ds.ReferencedRTPlanSequence = [ref_plan]

    # Latar dosis rendah (5 Gy), pusat PTV (x,y: 10..30 mm -> indeks 8..16) dosis tinggi (52 Gy)
    grid = np.full((10, 32, 32), 5000, dtype=np.uint16)
    grid[1:6, 8:17, 8:17] = 52000
    ds.PixelData = grid.tobytes()

    path = OUT_DIR / "RTDOSE.dcm"
    ds.save_as(path, write_like_original=False)
    return path


if __name__ == "__main__":
    print("Regenerated:", create_rtstruct(), create_rtplan(), create_rtdose())
