"""Tests for PDS4 table labels: special constants, valid ranges, and label errors."""

from pathlib import Path
from typing import Any

import numpy as np
from pds4_tools.reader.label_objects import Label
import pytest

from pdstable import PdsTable
from pdstable.pds4table import Pds4ColumnInfo, Pds4TableInfo

# A three-row character table whose four columns use Special_Constants in different ways
MINIMAL_PATH = 'test_files/pds4_minimal_table.xml'
MINIMAL_TABLE = 'pds4_minimal_table.tab'

# Each case is the expected values, mask, invalid values, and valid range of one column
# of the minimal table, loaded with VALID_RANGES.
VALID_RANGES: dict[str, tuple[float, float] | list[float]] = {'Value': (0., 10.)}
COLUMN_CASES: dict[str, tuple[list[Any], list[bool], set[Any], Any]] = {
    'Name': (['alpha', 'N/A', 'gamma'], [False, True, False], {'N/A'}, None),
    'Label': (['ONE', 'NONE', 'THREE'], [False, True, False], {'NONE'}, None),
    'Count': ([10, -999, 150], [False, True, True], {-999, 'UNK'}, (0, 100)),
    'Value': ([1.5, 2.5, 99.], [False, False, True], set(), (0., 10.)),
}

# Each case is a list of (old, new) label text edits, the table_file argument, and the
# exception the edited label raises.
LABEL_ERROR_CASES: dict[str, tuple[list[tuple[str, str]], Any, type[Exception], str]] = {
    'no_file_area': ([('Product_Ancillary', 'Product_Context')], None,
                     ValueError, 'does not contain any table file info'),
    'no_file': ([('<File>', '<File_Other>'), ('</File>', '</File_Other>')], None,
                ValueError, '"File/file_name" element not found in PDS4 label'),
    'empty_file': ([('<file_name>pds4_minimal_table.tab</file_name>', '')], None,
                   ValueError, '"File/file_name" element not found in PDS4 label'),
    'empty_file_name': ([('>pds4_minimal_table.tab<', '><')], 'pds4',
                        ValueError, '"File/file_name" element not found in PDS4 label'),
    'table_file_out_of_range': ([], 2,
                                ValueError, r'The table_file parameter \(2\) is out of the '
                                            'valid range 1 to 1'),
    'table_file_bad_type': ([], 1.5,
                            TypeError, 'table_file must be a string or integer'),
    'no_record': ([('Record_Character', 'Record_Other')], None,
                  ValueError, f'No Record element found for "{MINIMAL_TABLE}"'),
    'no_field': ([('Field_Character', 'Field_Other')], None,
                 ValueError, f'No Field element found for "{MINIMAL_TABLE}"'),
    'binary': ([('Table_Character', 'Table_Binary'), ('Record_Character', 'Record_Binary'),
                ('Field_Character', 'Field_Binary')], None,
               ValueError, f'Binary table is not supported for "{MINIMAL_TABLE}"'),
    'no_records': ([('<records>3</records>', '')], None,
                   ValueError, f'Missing or bad "records" element for "{MINIMAL_TABLE}"'),
    'bad_fields': ([('<fields>4</fields>', '<fields>four</fields>')], None,
                   ValueError, f'Missing or bad "fields" element for "{MINIMAL_TABLE}"'),
    'bad_data_type': ([('ASCII_Real', 'ASCII_Unknown')], None,
                      ValueError, 'unsupported data type: ASCII_Unknown'),
}


@pytest.fixture(scope='module')
def minimal_table() -> PdsTable:
    """The minimal table, with a valid range given for its Value column."""
    return PdsTable(MINIMAL_PATH, valid_ranges=VALID_RANGES)


@pytest.mark.parametrize('column', COLUMN_CASES)
def test_special_constants_and_valid_ranges(minimal_table: PdsTable, column: str) -> None:
    """Special_Constants and valid_ranges set the invalid values, range, and mask."""
    values, mask, invalid_values, valid_range = COLUMN_CASES[column]
    info = minimal_table.column_info_dict[column]
    assert info.invalid_values == invalid_values
    assert info.valid_range == valid_range
    np.testing.assert_array_equal(minimal_table.get_column(column), values)
    np.testing.assert_array_equal(minimal_table.get_column_mask(column), mask)


@pytest.mark.parametrize(('edits', 'table_file', 'error', 'message'),
                         LABEL_ERROR_CASES.values(), ids=LABEL_ERROR_CASES.keys())
def test_label_errors(tmp_path: Path, edits: list[tuple[str, str]], table_file: Any,
                      error: type[Exception], message: str) -> None:
    """A label with a missing or unsupported element raises an error that says so."""
    text = Path(MINIMAL_PATH).read_text(encoding='utf-8')
    for old, new in edits:
        assert old in text
        text = text.replace(old, new)
    label_file = tmp_path / Path(MINIMAL_PATH).name
    label_file.write_text(text, encoding='utf-8')
    with pytest.raises(error, match=message):
        PdsTable(label_file, table_file=table_file)


@pytest.mark.parametrize('form', ['none', 'label', 'dict'])
def test_table_info_defaults_and_label_contents(form: str) -> None:
    """Pds4TableInfo accepts label_contents as a Label, a dict, or None."""
    label_contents: Label | dict[str, Any] | None = None
    if form == 'label':
        label_contents = Label.from_file(MINIMAL_PATH)
    elif form == 'dict':
        label_contents = Label.from_file(MINIMAL_PATH).to_dict()
    info = Pds4TableInfo(MINIMAL_PATH, label_contents=label_contents)
    assert info.table_file_name == MINIMAL_TABLE
    assert info.rows == 3
    assert info.column_info_dict['Value'].invalid_values == set()
    assert info.column_info_dict['Value'].valid_range is None


def test_table_info_bad_label_contents_raises() -> None:
    """label_contents of any other type raises TypeError."""
    with pytest.raises(TypeError,
                       match=r'label_contents must be a pds4_tools\.Label object'):
        Pds4TableInfo(MINIMAL_PATH, label_contents='not a label')


def test_column_info_defaults() -> None:
    """Pds4ColumnInfo with default arguments has no invalid values or valid range."""
    node = {'name': 'Value', 'field_number': '4', 'field_location': '19',
            'data_type': 'ASCII_Real', 'field_length': '5'}
    info = Pds4ColumnInfo(node, 3)
    assert info.invalid_values == set()
    assert info.valid_range is None
    assert info.dtype0 == ('S5', 18)
