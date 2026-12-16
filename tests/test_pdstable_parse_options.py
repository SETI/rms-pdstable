"""Tests for the PdsTable options that parse a table row by row."""

from typing import Any

import numpy as np
import pytest

from pdstable import PdsTable

INDEX_PATH = 'test_files/cassini_iss_index.lbl'
EDITED_PATH = 'test_files/cassini_iss_index_edited.lbl'


def _ymd_time(lines: list[bytes]) -> list[bytes]:
    """Rewrite row 1's START_TIME, which is in day-of-year form, as year-month-day."""
    return [line.replace(b'2007-312T03:31:14.372', b'2007-11-08T03:31:14.3')
            for line in lines]


def _illegal_malgo(value: str) -> str:
    """Make the INST_CMPRS_PARAM items equal to 41 illegal integers."""
    return value.replace('41', 'X1')


def _drop_last_byte(lines: list[bytes]) -> list[bytes]:
    """Shorten every row by one byte."""
    return [line[:-1] for line in lines]


def test_column_options_on_row_by_row_paths() -> None:
    """Time columns, multi-item columns, and replacements are parsed row by row."""
    # A time column mixing two formats, a multi-item column with illegal items, and
    # replacements given in every combination of str and bytes
    with pytest.warns(UserWarning, match='INST_CMPRS_PARAM') as record:
        table = PdsTable(INDEX_PATH, row_range=(0, 4),
                         columns=['INSTRUMENT_ID', 'START_TIME', 'INST_CMPRS_PARAM'],
                         table_callback=_ymd_time, times=['START_TIME'],
                         valid_ranges={'START_TIME': [247764706., 247764739.]},
                         callbacks={'INST_CMPRS_PARAM': _illegal_malgo},
                         nostrip=['INST_CMPRS_PARAM'],
                         replacements={'INSTRUMENT_ID': {b'ISSNA': b'NAC', 'ISSWA': 'WAC',
                                                         'ISSXX': 0}})
    assert [str(w.message) for w in record] == [
        '2 illegally formatted int values in column INST_CMPRS_PARAM; first example is '
        '"X1"']

    np.testing.assert_array_equal(table.get_column('INSTRUMENT_ID'),
                                  ['NAC', 'WAC', 'NAC', 'WAC'])

    # The default relative tolerance would allow minutes of error in TAI seconds
    assert table.get_column('START_TIME') == pytest.approx(
        [247764705.392, 247764707.3, 247764738.832, 247764739.132], abs=1.e-6)
    np.testing.assert_array_equal(table.get_column_mask('START_TIME'),
                                  [True, False, False, True])

    unset = -2147483648
    assert table.get_column('INST_CMPRS_PARAM') == [
        (unset, unset, unset, unset), ('         X1', 1, 0, 1),
        (unset, unset, unset, unset), ('         X1', 1, 0, 1)]
    np.testing.assert_array_equal(table.get_column_mask('INST_CMPRS_PARAM')[1],
                                  [True, False, False, False])


def test_table_callback_changing_row_length_raises() -> None:
    """A table_callback that changes the row length raises ValueError."""
    with pytest.raises(ValueError, match=r'^Error in row description:\nold dtype = \|S3056;'):
        PdsTable(INDEX_PATH, row_range=(0, 1), table_callback=_drop_last_byte)


def test_valid_range_masks_around_illegally_formatted_values() -> None:
    """A valid range masks the values outside it and leaves illegal values masked."""
    with pytest.warns(UserWarning, match='25 illegally formatted float values in '
                                         'column BIAS_STRIP_MEAN'):
        unranged = PdsTable(EDITED_PATH, columns=['BIAS_STRIP_MEAN'])
    with pytest.warns(UserWarning, match='25 illegally formatted float values in '
                                         'column BIAS_STRIP_MEAN'):
        table = PdsTable(EDITED_PATH, columns=['BIAS_STRIP_MEAN'],
                         valid_ranges={'BIAS_STRIP_MEAN': [10., 30.]})

    values = unranged.get_column('BIAS_STRIP_MEAN')
    outside = [not isinstance(v, str) and not 10. <= v <= 30. for v in values]
    expected = unranged.get_column_mask('BIAS_STRIP_MEAN') | np.array(outside)
    assert sum(outside) == 50
    assert list(table.get_column('BIAS_STRIP_MEAN')) == list(values)
    np.testing.assert_array_equal(table.get_column_mask('BIAS_STRIP_MEAN'), expected)


@pytest.mark.parametrize('key', ['N1573186009_1.IMG', 'N1573186009_1.IMG     '],
                         ids=['stripped', 'padded'])
def test_string_replacement_matches_a_padded_string(key: str) -> None:
    """A replacement key matches a padded string with or without its padding."""
    table = PdsTable(INDEX_PATH, columns=['FILE_NAME'], row_range=(0, 2),
                     replacements={'FILE_NAME': {key: 'renamed'}})
    assert list(table.get_column('FILE_NAME')) == ['renamed', 'W1573186009_1.IMG']


@pytest.mark.parametrize('key', ['22.5', '       22.5'], ids=['stripped', 'padded'])
def test_string_replacement_matches_a_padded_number(key: str) -> None:
    """A string replacement key matches a padded number with or without its padding."""
    table = PdsTable(INDEX_PATH, columns=['BIAS_STRIP_MEAN'],
                     replacements={'BIAS_STRIP_MEAN': {key: '-1.e32'}})
    values = table.get_column('BIAS_STRIP_MEAN')
    assert np.sum(values == 22.5) == 0
    assert np.sum(values == -1.e32) == 511


@pytest.mark.parametrize(('column', 'key', 'after', 'expected'), [
    ('FILE_NAME', 'N1573186009_1.IMG', 'N1573186009_1.IMG.REPLACED.FILE.NAME',
     'N1573186009_1.IMG.REPLACED.FILE.NAME'),
    ('BIAS_STRIP_MEAN', '31.998693', '1234567.8901234', 1234567.8901234),
], ids=['string', 'number'])
def test_replacement_longer_than_the_column(column: str, key: str, after: str,
                                            expected: Any) -> None:
    """A replacement longer than the column's width is not truncated."""
    table = PdsTable(INDEX_PATH, columns=[column], row_range=(0, 1),
                     replacements={column: {key: after}})
    assert table.get_column(column)[0] == expected
