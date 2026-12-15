"""Tests for finding PdsTable rows by value, file specification, and file name."""

from collections.abc import Callable
from typing import Any

import pytest

from pdstable import PdsTable

INDEX_PATH = 'test_files/cassini_iss_index.lbl'

# The first six rows of the Cassini index alternate between the narrow-angle (N...) and
# wide-angle (W...) cameras
ROW_RANGE = (0, 6)
DATA_DIR = 'data/1573186009_1573197826/'
COLUMNS = ['FILE_NAME', 'FILE_SPECIFICATION_NAME', 'VOLUME_ID', 'FILTER_NAME',
           'EXPOSURE_DURATION', 'INSTRUMENT_ID']

# Each case is the keyword arguments of find_row_indices and the rows they select
FIND_CASES: dict[str, tuple[dict[str, Any], list[int]]] = {
    'exact': ({'EXPOSURE_DURATION': 2000.}, [0, 4]),
    'masked_value_never_matches': ({'EXPOSURE_DURATION': 560.}, []),
    'lowercase_substring': ({'lowercase': True, 'substrings': ['FILE_NAME'],
                             'FILE_NAME_lower': 'w15731860'}, [1, 3]),
    'substring_in_every_item': ({'substrings': ['FILTER_NAME'], 'FILTER_NAME': 'C'},
                                [2, 3]),
    'exact_needs_every_item': ({'FILTER_NAME': 'CL1'}, []),
    'limit': ({'limit': 2, 'INSTRUMENT_ID': 'ISSWA'}, [1, 3]),
}

# Each case is a lookup that finds no row and the message of the ValueError it raises
NOT_FOUND_CASES: dict[str, tuple[Callable[[PdsTable], Any], str]] = {
    'find_row_index': (lambda t: t.find_row_index(INSTRUMENT_ID='ISSXX'),
                       r"^row not found: \{'INSTRUMENT_ID': 'ISSXX'\}$"),
    'filespec_only': (lambda t: t.find_row_index_by_volume_filespec('data/x.IMG'),
                      r'^row not found: filespec=data/x\.IMG; $'),
    'volume_and_filespec': (lambda t: t.find_row_index_by_volume_filespec('COISS_9999',
                                                                          'data/x.IMG'),
                            r'^row not found: volume_id=COISS_9999; filespec=data/x\.IMG$'),
    'blank_volume': (lambda t: t.find_row_index_by_volume_filespec('', 'data/x.IMG'),
                     r'^row not found: filespec=data/x\.IMG$'),
}


def _to_vms(filespec: str) -> str:
    """Rewrite a Unix-style file specification in the VMS style of very old indices."""
    return filespec.replace('data/', '[data.').replace('/', ']')


@pytest.fixture(scope='module')
def index_table() -> PdsTable:
    """Six rows of the Cassini index, with row 2's exposure duration marked invalid."""
    return PdsTable(INDEX_PATH, row_range=ROW_RANGE, columns=COLUMNS,
                    invalid={'EXPOSURE_DURATION': [560.]})


@pytest.fixture(scope='module')
def vms_table() -> PdsTable:
    """Six rows of the Cassini index, with VMS-style file specifications."""
    return PdsTable(INDEX_PATH, row_range=ROW_RANGE, columns=COLUMNS,
                    callbacks={'FILE_SPECIFICATION_NAME': _to_vms})


@pytest.mark.parametrize(('params', 'expected'), FIND_CASES.values(),
                         ids=FIND_CASES.keys())
def test_find_row_indices(index_table: PdsTable, params: dict[str, Any],
                          expected: list[int]) -> None:
    """find_row_indices selects the rows whose values match, skipping masked values."""
    assert index_table.find_row_indices(**params) == expected


def test_find_row_wrappers(index_table: PdsTable) -> None:
    """find_row_index, find_rows, and find_row return the matching rows."""
    assert index_table.find_row_index(substrings=[], INSTRUMENT_ID='ISSWA') == 1
    assert [row['FILE_NAME'] for row in index_table.find_rows(INSTRUMENT_ID='ISSWA')] == [
        'W1573186009_1.IMG', 'W1573186041_1.IMG', 'W1573186192_1.IMG']
    assert index_table.find_row(EXPOSURE_DURATION=260.)['FILE_NAME'] == 'W1573186041_1.IMG'


@pytest.mark.parametrize(('call', 'message'), NOT_FOUND_CASES.values(),
                         ids=NOT_FOUND_CASES.keys())
def test_not_found_raises(index_table: PdsTable, call: Callable[[PdsTable], Any],
                          message: str) -> None:
    """A lookup that finds no row raises ValueError naming what was looked for."""
    with pytest.raises(ValueError, match=message):
        call(index_table)


@pytest.mark.parametrize(('table_name', 'filespec', 'substring', 'expected'), [
    ('index_table', '1573197826/W15731860', True, [1, 3]),
    ('vms_table', DATA_DIR + 'W1573186041_1.LBL', False, [3]),
], ids=['substring', 'vms'])
def test_find_by_volume_filespec(request: pytest.FixtureRequest, table_name: str,
                                 filespec: str, substring: bool,
                                 expected: list[int]) -> None:
    """Rows are found by volume and file specification, in Unix or VMS form."""
    table = request.getfixturevalue(table_name)
    assert table.find_row_indices_by_volume_filespec('COISS_2039', filespec,
                                                     substring=substring) == expected


def test_dicts_by_row_lowercase_values_only(index_table: PdsTable) -> None:
    """dicts_by_row can add lowercase values without lowercase keys."""
    row = index_table.dicts_by_row(lowercase=(False, True))[0]
    assert row['FILE_NAME_lower'] == 'n1573186009_1.img'
    assert 'file_name' not in row


def test_filename_index() -> None:
    """The file name index groups rows by key length and leaves out masked names."""
    # Five-character keys put the N and W files in two groups; row 1 is masked
    table = PdsTable(INDEX_PATH, row_range=ROW_RANGE,
                     columns=['FILE_SPECIFICATION_NAME', 'VOLUME_ID'], filename_keylen=5,
                     invalid={'FILE_SPECIFICATION_NAME': [DATA_DIR + 'W1573186009_1.IMG']})
    assert table.filespec_column_index() == 0
    assert table.bundle_column_index() == 1
    assert table.row_indices_by_filename_key('n1573') == [0, 2, 4]
    assert [row['FILE_SPECIFICATION_NAME'] for row in table.rows_by_filename_key('W1573')] == [
        DATA_DIR + 'W1573186041_1.IMG', DATA_DIR + 'W1573186192_1.IMG']
    assert table.filename_keys == ['N1573', 'W1573']
