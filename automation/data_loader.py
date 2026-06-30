from dataclasses import dataclass
from typing import Dict, List, Tuple

import pandas as pd


@dataclass
class DataRow:
    index: int  # 1-based data row number within the source sheet
    excel_row: int  # 1-based physical Excel row number for logging
    month: str  # YYYY-MM parsed from Datetime column
    sheet_name: str
    unit_value: str
    number: str
    u_values: Dict[str, str]


def _normalize_value(value) -> str:
    if pd.isna(value):
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _normalize_col_name(name: str) -> str:
    """
    Normalize column names: lowercase, remove spaces, dots, and underscores.
    Helps tolerate 'No.Responden' vs 'No Responden', etc.
    """
    return (
        name.strip()
        .lower()
        .replace(" ", "")
        .replace(".", "")
        .replace("_", "")
        .replace("/", "")
    )


def _build_column_lookup(columns) -> Dict[str, str]:
    return {_normalize_col_name(col): col for col in columns}


def _get_column(lookup: Dict[str, str], candidates) -> str | None:
    for candidate in candidates:
        key = _normalize_col_name(candidate)
        if key in lookup:
            return lookup[key]
    return None


def _is_empty_row(row) -> bool:
    return all(pd.isna(value) for value in row)


def _find_header_row(raw_df: pd.DataFrame) -> int | None:
    """
    Return a zero-based row index when a sheet appears to contain a header row.
    The attached 2026 workbook has no header; row 1 is already data.
    """
    max_scan = min(len(raw_df), 10)
    for idx in range(max_scan):
        values = [_normalize_col_name(str(value)) for value in raw_df.iloc[idx].tolist()]
        has_datetime = any(
            value in {"datetime", "tanggal", "date"} for value in values
        )
        has_unit = any(
            value
            in {"unitruangan", "unit", "ruangan", "unitruang"}
            for value in values
        )
        u_count = sum(1 for i in range(1, 10) if f"u{i}" in values)
        if has_datetime and has_unit and u_count >= 5:
            return idx
    return None


def _sheet_data_row_count(raw_df: pd.DataFrame) -> int:
    header_row = _find_header_row(raw_df)
    start_idx = header_row + 1 if header_row is not None else 0
    return sum(
        1 for _, row in raw_df.iloc[start_idx:].iterrows() if not _is_empty_row(row)
    )


def _select_sheet_names(excel: pd.ExcelFile, sheet_mode: str) -> tuple[list[str], list[str]]:
    warnings: List[str] = []
    all_names = list(excel.sheet_names)

    if sheet_mode == "first":
        return all_names[:1], warnings
    if sheet_mode == "all":
        return all_names, warnings
    if sheet_mode != "auto":
        raise ValueError("sheet_mode harus salah satu dari: auto, first, all")

    if len(all_names) <= 1:
        return all_names, warnings

    counts: Dict[str, int] = {}
    for sheet_name in all_names:
        raw_df = pd.read_excel(excel, sheet_name=sheet_name, header=None)
        counts[sheet_name] = _sheet_data_row_count(raw_df)

    first_sheet = all_names[0]
    rest_total = sum(counts[name] for name in all_names[1:])
    if counts[first_sheet] > 0 and counts[first_sheet] == rest_total:
        warnings.append(
            "Info: sheet pertama "
            f"'{first_sheet}' terlihat sebagai agregat ({counts[first_sheet]} baris) "
            "dan dilewati agar data tidak diproses dua kali. "
            "Gunakan SHEET_MODE=all jika memang ingin memproses semua sheet."
        )
        return all_names[1:], warnings

    return all_names, warnings


def _parse_month(value, sheet_name: str, excel_row: int) -> str:
    tanggal = pd.to_datetime(value, errors="coerce")
    if pd.isna(tanggal):
        raise ValueError(
            f"Tanggal tidak valid pada sheet '{sheet_name}' baris Excel {excel_row}: "
            f"{value!r}"
        )
    return tanggal.strftime("%Y-%m")


def _load_rows_from_header_sheet(
    raw_df: pd.DataFrame,
    sheet_name: str,
    header_row: int,
    start_row: int,
    warnings: List[str],
    numbering_mode: str,
) -> List[DataRow]:
    columns = [_normalize_value(value) for value in raw_df.iloc[header_row].tolist()]
    df = raw_df.iloc[header_row + 1 :].copy()
    df.columns = columns
    lookup = _build_column_lookup(df.columns)

    datetime_col = _get_column(lookup, ["Datetime", "Tanggal", "Date"])
    unit_col = _get_column(
        lookup, ["Unit/Ruangan", "Unit", "Ruangan", "Unit Ruangan", "Unit/Ruang"]
    )
    nomor_col = _get_column(
        lookup,
        [
            "No.Responden",
            "No Responden",
            "NoResponden",
            "Nomor",
            "No",
            "Responden",
        ],
    )

    missing = []
    if not datetime_col:
        missing.append("Datetime/Tanggal")
    if not unit_col:
        missing.append("Unit/Ruangan")

    u_cols: Dict[int, str] = {}
    for i in range(1, 10):
        col = _get_column(lookup, [f"U{i}"])
        if not col:
            missing.append(f"U{i}")
        else:
            u_cols[i] = col

    if missing:
        raise ValueError(
            f"Kolom wajib belum lengkap di sheet '{sheet_name}': {', '.join(missing)}"
        )

    if numbering_mode == "column-q" and not nomor_col:
        warnings.append(
            f"Peringatan: sheet '{sheet_name}' tidak memiliki kolom No.Responden; "
            "akan mencoba mengambil nomor dari kolom Q."
        )

    rows: List[DataRow] = []
    data_idx = 0
    for raw_idx, row in df.iterrows():
        if _is_empty_row(row):
            continue

        data_idx += 1
        if data_idx < start_row:
            continue

        excel_row = raw_idx + 1
        if numbering_mode == "column-q":
            if nomor_col:
                number_value = _normalize_value(row[nomor_col])
            elif len(row) >= 17:
                number_value = _normalize_value(row.iloc[16])
            else:
                number_value = ""
            if not number_value:
                raise ValueError(
                    f"No.Responden kosong pada sheet '{sheet_name}' "
                    f"baris Excel {excel_row}. Isi kolom Q atau gunakan mode auto."
                )
        else:
            number_value = ""

        rows.append(
            DataRow(
                index=data_idx,
                excel_row=excel_row,
                month=_parse_month(row[datetime_col], sheet_name, excel_row),
                sheet_name=sheet_name,
                unit_value=_normalize_value(row[unit_col]),
                number=number_value,
                u_values={
                    f"u{i}": _normalize_value(row[u_cols[i]]) for i in range(1, 10)
                },
            )
        )

    return rows


def _load_rows_from_position_sheet(
    raw_df: pd.DataFrame,
    sheet_name: str,
    start_row: int,
    numbering_mode: str,
) -> List[DataRow]:
    required_col_count = 16  # A:G and H:P (U1-U9)
    if raw_df.shape[1] < required_col_count:
        raise ValueError(
            f"Sheet '{sheet_name}' hanya memiliki {raw_df.shape[1]} kolom; "
            "format tanpa header membutuhkan minimal kolom A sampai P."
        )
    if numbering_mode == "column-q" and raw_df.shape[1] < 17:
        raise ValueError(
            f"Sheet '{sheet_name}' belum memiliki kolom Q untuk No.Responden."
        )

    rows: List[DataRow] = []
    data_idx = 0
    for raw_idx, row in raw_df.iterrows():
        if _is_empty_row(row):
            continue

        data_idx += 1
        if data_idx < start_row:
            continue

        excel_row = raw_idx + 1
        if numbering_mode == "column-q":
            number_value = _normalize_value(row.iloc[16])
            if not number_value:
                raise ValueError(
                    f"No.Responden kosong pada sheet '{sheet_name}' "
                    f"baris Excel {excel_row}. Isi kolom Q atau gunakan mode auto."
                )
        else:
            number_value = ""

        rows.append(
            DataRow(
                index=data_idx,
                excel_row=excel_row,
                month=_parse_month(row.iloc[0], sheet_name, excel_row),
                sheet_name=sheet_name,
                unit_value=_normalize_value(row.iloc[6]),
                number=number_value,
                u_values={
                    f"u{i}": _normalize_value(row.iloc[6 + i])
                    for i in range(1, 10)
                },
            )
        )

    return rows


def load_rows(
    file_path: str,
    start_row: int = 1,
    sheet_mode: str = "auto",
    numbering_mode: str = "auto",
    numbering_start: str = "001",
) -> Tuple[List[DataRow], List[str]]:
    """
    Load Excel data and return normalized rows ready for form filling.
    start_row is 1-based (row 1 is the first data row in the sheet).
    sheet_mode:
    - auto: process all data sheets, but skip first sheet if it is an aggregate.
    - first: keep legacy behavior and process only the first sheet.
    - all: process every sheet, including possible aggregate sheets.
    """
    if numbering_mode not in {"auto", "column-q"}:
        raise ValueError("numbering_mode harus salah satu dari: auto, column-q")
    if numbering_mode == "auto" and not (
        len(numbering_start) == 3 and numbering_start.isdigit()
    ):
        raise ValueError("numbering_start wajib format 3 digit, contoh: 001")

    excel = pd.ExcelFile(file_path)
    sheet_names, warnings = _select_sheet_names(excel, sheet_mode)
    rows: List[DataRow] = []
    sheet_summaries = []

    for sheet_name in sheet_names:
        raw_df = pd.read_excel(excel, sheet_name=sheet_name, header=None)
        header_row = _find_header_row(raw_df)
        if header_row is None:
            sheet_rows = _load_rows_from_position_sheet(
                raw_df, sheet_name, start_row, numbering_mode
            )
            warnings.append(
                f"Info: sheet '{sheet_name}' tidak memiliki header; "
                "menggunakan posisi kolom A=Tanggal, G=Unit/Ruangan, "
                "H:P=U1-U9"
                + (
                    ", Q=No.Responden."
                    if numbering_mode == "column-q"
                    else "; No.Responden dibuat otomatis."
                )
            )
        else:
            sheet_rows = _load_rows_from_header_sheet(
                raw_df,
                sheet_name,
                header_row,
                start_row,
                warnings,
                numbering_mode,
            )
        rows.extend(sheet_rows)
        sheet_summaries.append(f"{sheet_name}={len(sheet_rows)}")

    if numbering_mode == "auto":
        start_number = int(numbering_start)
        counters: Dict[str, int] = {}
        for row in rows:
            counters.setdefault(row.month, start_number)
            row.number = f"{counters[row.month]:03d}"
            counters[row.month] += 1
        warnings.append(
            f"Info: No.Responden dibuat otomatis mulai {numbering_start} "
            "untuk setiap bulan."
        )
    else:
        warnings.append("Info: No.Responden diambil dari kolom Q/kolom No.Responden.")

    if sheet_summaries:
        warnings.append(
            "Info: sheet diproses: " + ", ".join(sheet_summaries)
        )

    return rows, warnings
