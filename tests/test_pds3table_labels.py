"""Tests for PDS3 table labels that are missing required elements."""

from pathlib import Path

import pytest

from pdstable import PdsTable
from pdstable.pds3table import Pds3TableInfo

EDITED_PATH = 'test_files/cassini_iss_index_edited.lbl'

# Each case is the label text to delete (its first occurrence) and the resulting error
LABEL_ERROR_CASES: dict[str, tuple[str, str]] = {
    'no_interchange_format': ('  INTERCHANGE_FORMAT     = ASCII\r\n',
                              'Table interchange format not specified in label'),
    'no_rows': ('  ROWS                   = 100\r\n',
                "Table definition is missing required field: 'ROWS'"),
    'no_start_byte': ('    START_BYTE   = 2\r\n',
                      "Column definition is missing required field: 'START_BYTE'"),
}


@pytest.mark.parametrize(('deleted', 'message'), LABEL_ERROR_CASES.values(),
                         ids=LABEL_ERROR_CASES.keys())
def test_label_errors(deleted: str, message: str) -> None:
    """A label missing a required element raises ValueError saying what is missing."""
    text = Path(EDITED_PATH).read_bytes().decode('latin-1')
    assert deleted in text
    with pytest.raises(ValueError, match=message):
        PdsTable(EDITED_PATH, label_contents=text.replace(deleted, '', 1))


def test_table_info_defaults() -> None:
    """Pds3TableInfo with default arguments has no invalid values or valid ranges."""
    info = Pds3TableInfo(EDITED_PATH)
    assert info.rows == 100
    assert info.column_info_dict['FILE_NAME'].invalid_values == set()
    assert info.column_info_dict['FILE_NAME'].valid_range is None
