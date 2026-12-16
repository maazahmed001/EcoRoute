"""Irregular CSV drive-cycle parser, strict validator, and sample dataset loader.

Implements SRS FR-02.1 - FR-02.3, NFR-06, and NFR-11:
- Accepts file paths, raw bytes, file-like buffers, or Streamlit UploadedFile objects.
- Tolerates whitespace/case variations in headers (time_sec, speed_kmh).
- Enforces file size <= 5 MB, >= 4 rows, finite numeric values (no eval),
  strictly increasing timestamps, and 0 <= speed_kmh <= 300.
- Raises descriptive ValueError messages pinpointing exact CSV row numbers.
"""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO, Dict, List, Optional, TextIO, Union

MAX_CSV_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB (NFR-11)
MIN_TELEMETRY_ROWS = 4  # FR-02.2
MIN_SPEED_KMH = 0.0
MAX_SPEED_KMH = 300.0
REQUIRED_COLUMNS = ("time_sec", "speed_kmh")

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"

SAMPLE_DATASET_CATALOG: Dict[str, Dict[str, str]] = {
    "urban_stop_and_go": {
        "filename": "urban_stop_and_go.csv",
        "label": "Urban Stop-and-Go (Uneven 2-7s Gaps)",
        "description": "City traffic with frequent stops, brisk launches, and regenerative braking zones.",
    },
    "highway_cruise": {
        "filename": "highway_cruise.csv",
        "label": "Highway Cruise (Uneven 5-15s Gaps)",
        "description": "Sustained high-speed motorway cruising highlighting aerodynamic drag scaling.",
    },
    "mixed_karachi_commute": {
        "filename": "mixed_karachi_commute.csv",
        "label": "Mixed Karachi Commute (City + Shahrah-e-Faisal)",
        "description": "Stop-start urban traffic transitioning into fast Shahrah-e-Faisal cruise and back.",
    },
}


@dataclass(frozen=True)
class TripDataset:
    """Validated irregular drive-cycle telemetry dataset."""

    trip_name: str
    source_filename: str
    time_sec: List[float]
    speed_kmh: List[float]
    raw_point_count: int
    duration_sec: float
    min_gap_sec: float
    max_gap_sec: float
    mean_gap_sec: float
    is_uniform: bool

    def to_telemetry_records(self) -> List[Dict[str, Any]]:
        """Convert raw points to database-ready dicts for trip_telemetry_points."""
        return [
            {
                "time_sec": t,
                "speed_kmh": v,
                "acceleration_ms2": None,
                "power_kw": None,
                "is_interpolated": 0,
            }
            for t, v in zip(self.time_sec, self.speed_kmh)
        ]


def _read_source_bytes(
    source: Union[str, Path, bytes, bytearray, BinaryIO, TextIO],
    source_filename: Optional[str] = None,
) -> tuple[bytes, str]:
    """Read raw bytes from a path, bytes buffer, or file-like object with size check."""
    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.exists():
            raise FileNotFoundError(f"CSV file not found: {path}")
        if not path.is_file():
            raise ValueError(f"Expected a CSV file path, got directory/non-file: {path}")
        file_size = path.stat().st_size
        if file_size > MAX_CSV_SIZE_BYTES:
            raise ValueError(
                f"CSV file '{path.name}' exceeds the 5 MB limit ({file_size / (1024 * 1024):.2f} MB)."
            )
        return path.read_bytes(), source_filename or path.name

    if isinstance(source, (bytes, bytearray)):
        raw = bytes(source)
        if len(raw) > MAX_CSV_SIZE_BYTES:
            raise ValueError(
                f"CSV payload exceeds the 5 MB limit ({len(raw) / (1024 * 1024):.2f} MB)."
            )
        return raw, source_filename or "uploaded_drive_cycle.csv"

    if hasattr(source, "read"):
        inferred_name = source_filename or getattr(source, "name", "uploaded_drive_cycle.csv")
        if hasattr(source, "seek"):
            try:
                source.seek(0)
            except Exception:
                pass
        content = source.read(MAX_CSV_SIZE_BYTES + 1)
        if isinstance(content, str):
            raw = content.encode("utf-8")
        elif isinstance(content, (bytes, bytearray)):
            raw = bytes(content)
        else:
            raise ValueError("Unsupported file-like object content type for CSV parsing.")
        if len(raw) > MAX_CSV_SIZE_BYTES:
            raise ValueError("Uploaded CSV exceeds the 5 MB size limit.")
        return raw, str(inferred_name)

    raise TypeError(f"Unsupported CSV source type: {type(source).__name__}")


def _parse_finite_float(raw_value: str, field_name: str, row_num: int) -> float:
    text = raw_value.strip()
    if text == "":
        raise ValueError(f"Row {row_num}: missing value for '{field_name}'.")
    try:
        val = float(text)
    except ValueError as exc:
        raise ValueError(
            f"Row {row_num}: invalid numeric value '{text}' for '{field_name}'."
        ) from exc
    if not math.isfinite(val):
        raise ValueError(f"Row {row_num}: non-finite value '{text}' for '{field_name}'.")
    return 0.0 if val == 0.0 else val


def load_drive_cycle_csv(
    source: Union[str, Path, bytes, bytearray, BinaryIO, TextIO],
    trip_name: Optional[str] = None,
    source_filename: Optional[str] = None,
) -> TripDataset:
    """Parse and strictly validate an irregular (time_sec, speed_kmh) CSV file.

    Args:
        source: Path to CSV, bytes, or file-like object (e.g., Streamlit UploadedFile).
        trip_name: Optional human-readable label for the trip.
        source_filename: Optional filename override for metadata.

    Returns:
        Validated ``TripDataset``.

    Raises:
        ValueError: With exact row-level diagnostics if validation fails.
        FileNotFoundError: If a path source does not exist.
    """
    raw_bytes, filename = _read_source_bytes(source, source_filename=source_filename)
    if not raw_bytes.strip():
        raise ValueError("CSV file is empty.")

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("CSV file is not valid UTF-8 text.") from exc

    reader = csv.reader(io.StringIO(text))
    try:
        raw_headers = next(reader)
    except StopIteration as exc:
        raise ValueError("CSV file contains no header row.") from exc

    normalized_headers = [h.strip().lower() for h in raw_headers]
    header_index: Dict[str, int] = {}
    for idx, name in enumerate(normalized_headers):
        if name and name not in header_index:
            header_index[name] = idx

    missing = [col for col in REQUIRED_COLUMNS if col not in header_index]
    if missing:
        raise ValueError(
            f"CSV header missing required column(s) {missing}. "
            f"Expected 'time_sec' and 'speed_kmh'; found {raw_headers}."
        )

    time_idx = header_index["time_sec"]
    speed_idx = header_index["speed_kmh"]

    times: List[float] = []
    speeds: List[float] = []
    prev_time: Optional[float] = None

    for row_num, row in enumerate(reader, start=2):
        if not row or all(cell.strip() == "" for cell in row):
            continue

        max_needed = max(time_idx, speed_idx)
        if len(row) <= max_needed:
            raise ValueError(
                f"Row {row_num}: expected at least {max_needed + 1} columns, got {len(row)}."
            )

        t_val = _parse_finite_float(row[time_idx], "time_sec", row_num)
        v_val = _parse_finite_float(row[speed_idx], "speed_kmh", row_num)

        if t_val < 0.0:
            raise ValueError(
                f"Row {row_num}: time_sec must be >= 0, got {t_val}."
            )

        if prev_time is not None and t_val <= prev_time:
            raise ValueError(
                f"Row {row_num}: timestamps must be strictly increasing "
                f"(got {t_val} after {prev_time})."
            )

        if not (MIN_SPEED_KMH <= v_val <= MAX_SPEED_KMH):
            raise ValueError(
                f"Row {row_num}: speed_kmh must be between {MIN_SPEED_KMH:g} and "
                f"{MAX_SPEED_KMH:g} km/h, got {v_val}."
            )

        times.append(t_val)
        speeds.append(v_val)
        prev_time = t_val

    if len(times) < MIN_TELEMETRY_ROWS:
        raise ValueError(
            f"CSV must contain at least {MIN_TELEMETRY_ROWS} valid data rows; found {len(times)}."
        )

    gaps = [times[i + 1] - times[i] for i in range(len(times) - 1)]
    min_gap = min(gaps)
    max_gap = max(gaps)
    mean_gap = sum(gaps) / len(gaps)
    is_uniform = (max_gap - min_gap) <= 1e-6

    resolved_name = trip_name or Path(filename).stem.replace("_", " ").title()
    return TripDataset(
        trip_name=resolved_name,
        source_filename=Path(filename).name,
        time_sec=times,
        speed_kmh=speeds,
        raw_point_count=len(times),
        duration_sec=times[-1] - times[0],
        min_gap_sec=min_gap,
        max_gap_sec=max_gap,
        mean_gap_sec=mean_gap,
        is_uniform=is_uniform,
    )


def parse_csv_string(csv_text: str, trip_name: str = "Inline CSV") -> TripDataset:
    """Parse and validate CSV text directly from a string."""
    return load_drive_cycle_csv(
        csv_text.encode("utf-8"),
        trip_name=trip_name,
        source_filename="inline.csv",
    )


def list_sample_datasets(data_dir: Path = DEFAULT_DATA_DIR) -> List[Dict[str, Any]]:
    """Return metadata for bundled sample CSV datasets."""
    items: List[Dict[str, Any]] = []
    for key, meta in SAMPLE_DATASET_CATALOG.items():
        path = Path(data_dir) / meta["filename"]
        items.append(
            {
                "key": key,
                "label": meta["label"],
                "description": meta["description"],
                "filename": meta["filename"],
                "path": path,
                "exists": path.is_file(),
            }
        )
    return items


def load_sample_dataset(
    dataset_key: str,
    data_dir: Path = DEFAULT_DATA_DIR,
) -> TripDataset:
    """Load one of the 3 bundled sample drive-cycle CSV files by key or filename."""
    key_clean = dataset_key.strip().lower().removesuffix(".csv")
    if key_clean not in SAMPLE_DATASET_CATALOG:
        valid = ", ".join(sorted(SAMPLE_DATASET_CATALOG.keys()))
        raise ValueError(f"Unknown sample dataset '{dataset_key}'. Valid options: {valid}")
    meta = SAMPLE_DATASET_CATALOG[key_clean]
    csv_path = Path(data_dir) / meta["filename"]
    return load_drive_cycle_csv(csv_path, trip_name=meta["label"], source_filename=meta["filename"])
