"""Tests for reading PDS4 delimited tables (Table_Delimited) and their quoted fields."""

from pathlib import Path

import numpy as np
import pytest

from pdstable import PdsTable
from pdstable.utils import split_delimited_record


_LABEL = """<?xml version="1.0" encoding="UTF-8"?>
<Product_Ancillary xmlns="http://pds.nasa.gov/pds4/pds/v1">
    <File_Area_Ancillary>
        <File>
            <file_name>table.csv</file_name>
        </File>
        <Table_Delimited>
            <offset unit="byte">0</offset>
            <parsing_standard_id>PDS DSV 1</parsing_standard_id>
            <records>{records}</records>
            <record_delimiter>Carriage-Return Line-Feed</record_delimiter>
            <field_delimiter>{delimiter}</field_delimiter>
            <Record_Delimited>
                <fields>3</fields>
                <groups>0</groups>
                <maximum_record_length unit="byte">80</maximum_record_length>
                <Field_Delimited>
                    <name>Comment</name>
                    <field_number>1</field_number>
                    <data_type>ASCII_String</data_type>
                </Field_Delimited>
                <Field_Delimited>
                    <name>Count</name>
                    <field_number>2</field_number>
                    <data_type>ASCII_Integer</data_type>
                </Field_Delimited>
                <Field_Delimited>
                    <name>Note</name>
                    <field_number>3</field_number>
                    <data_type>ASCII_String</data_type>
                </Field_Delimited>
            </Record_Delimited>
        </Table_Delimited>
    </File_Area_Ancillary>
</Product_Ancillary>
"""


def _write_table(tmp_path: Path, rows: list[str], delimiter: str = 'Comma') -> Path:
    """Write a three-column delimited table and its PDS4 label.

    The columns are Comment (string), Count (integer) and Note (string).

    Parameters:
        tmp_path: The directory to write ``table.csv`` and ``table.xml`` into.
        rows: The records of the table, without their record delimiters; each is
            written followed by ``<CR><LF>``.
        delimiter: The value of the label's ``field_delimiter`` element.

    Returns:
        The path of the label.
    """

    (tmp_path / 'table.csv').write_bytes(''.join(row + '\r\n' for row in rows).encode())
    label = tmp_path / 'table.xml'
    label.write_text(_LABEL.format(records=len(rows), delimiter=delimiter))
    return label


@pytest.mark.parametrize(('record', 'delimiter', 'expected'), [
    (b'aaa,bbb,ccc\r\n', b',', [b'aaa', b'bbb', b'ccc']),
    (b'"aaa,bbb",ccc\n', b',', [b'aaa,bbb', b'ccc']),
    (b'aaa,"        bbb",        ccc\r\n', b',', [b'aaa', b'        bbb', b'        ccc']),
    (b'aaa,"",ccc\r\n', b',', [b'aaa', b'', b'ccc']),
    (b'aaa,,ccc\r\n', b',', [b'aaa', b'', b'ccc']),
    (b'aaa,bbb,\r\n', b',', [b'aaa', b'bbb', b'']),
    (b'"aaa","b|b",ccc', b',', [b'aaa', b'b|b', b'ccc']),
    (b'aaa|"b|b"|ccc\r\n', b'|', [b'aaa', b'b|b', b'ccc']),
    (b'a\t"b\tc"\r\n', b'\t', [b'a', b'b\tc']),
    (b'aaa, "b,b"\r\n', b',', [b'aaa', b' "b', b'b"']),
    (b'"aaa,bbb\r\n', b',', [b'"aaa', b'bbb']),
    (b'a"b,c\r\n', b',', [b'a"b', b'c']),
    (b'"a"b,c",1\r\n', b',', [b'a"b,c', b'1']),
], ids=['plain', 'quoted_delimiter', 'spaces_kept', 'quoted_empty', 'empty',
        'trailing_empty', 'no_terminator', 'vertical_bar', 'tab',
        'quote_not_first_is_literal', 'unclosed_quote_is_literal', 'inner_quote',
        'quote_inside_quotes'])
def test_split_delimited_record(record: bytes, delimiter: bytes,
                                expected: list[bytes]) -> None:
    """A record splits into fields, and quotes bound a field only as its first and last."""
    # PDS4 Standards Reference 4C.1
    # utils has no stub (only the pdstable package API does), so its functions are untyped
    fields = split_delimited_record(record, delimiter)  # type: ignore[no-untyped-call]
    assert fields == expected


def test_quoted_field_holding_the_delimiter(tmp_path: Path) -> None:
    """A quoted field may hold the field delimiter, and an empty quoted field is empty."""
    label = _write_table(tmp_path, ['"Calibration frame, dark",1,plain',
                                    'Plain,2,"quoted, too"',
                                    '"",3,""'])
    table = PdsTable(label)
    assert list(table.column_values['Comment']) == ['Calibration frame, dark', 'Plain', '']
    assert list(table.column_values['Count']) == [1, 2, 3]
    assert list(table.column_values['Note']) == ['plain', 'quoted, too', '']


def test_quoted_field_in_rows_read_one_at_a_time(tmp_path: Path) -> None:
    """Quoted fields are split the same way when rows are read in chunks of one."""
    label = _write_table(tmp_path, ['"a, b",1,x', 'c,2,"y, z"'])
    rows = list(PdsTable(label, defer_load=True).iter_dicts(chunk_rows=1))
    assert [row['Note'] for row in rows] == ['x', 'y, z']


def test_wrong_field_count_found_while_reading_one_row_at_a_time(tmp_path: Path) -> None:
    """A record with too many fields is reported by its number in the whole table."""
    # The record is numbered within the whole table, not within the chunk read
    label = _write_table(tmp_path, ['a,1,b', 'c,2,d', 'e,3,f,g'])
    rows = PdsTable(label, defer_load=True).iter_dicts(chunk_rows=1)
    with pytest.raises(ValueError, match=r'record 3 of .*table\.csv has 4 fields'):
        list(rows)


def test_quoted_vertical_bar_delimiter(tmp_path: Path) -> None:
    """Quoting works with the vertical bar as the field delimiter."""
    label = _write_table(tmp_path, ['"a|b"|1|c', 'd|2|"e|f"'], delimiter='Vertical Bar')
    table = PdsTable(label)
    assert list(table.column_values['Comment']) == ['a|b', 'd']
    assert list(table.column_values['Note']) == ['c', 'e|f']


def test_record_with_the_wrong_number_of_fields(tmp_path: Path) -> None:
    """Loading a table with a record of the wrong field count raises ValueError."""
    label = _write_table(tmp_path, ['a,1,b', 'c,2,d,e'])
    with pytest.raises(ValueError, match=r'record 2 of .*table\.csv has 4 fields; '
                                         r'the label says 3'):
        PdsTable(label)


def test_unquoted_values_unchanged(tmp_path: Path) -> None:
    """Unquoted values keep their spaces under nostrip and are stripped otherwise."""
    label = _write_table(tmp_path, ['  a  ,1, b'])
    table = PdsTable(label, nostrip=['Comment'])
    assert table.column_values['Comment'][0] == '  a  '
    assert np.all(table.column_values['Note'] == np.array(['b']))


def test_many_fields_after_an_unclosed_quote() -> None:
    """A long record whose quotes never close a field splits in linear time."""
    record = b'"x,' * 8000 + b'z\r\n'
    fields = split_delimited_record(record, b',')  # type: ignore[no-untyped-call]
    assert fields == [b'"x'] * 8000 + [b'z']


def test_table_without_a_maximum_record_length(tmp_path: Path) -> None:
    """A delimited table whose label omits maximum_record_length is read."""
    label = _write_table(tmp_path, ['one,1,a', 'two,2,b'])
    line = '                <maximum_record_length unit="byte">80</maximum_record_length>\n'
    text = label.read_text()
    assert line in text
    label.write_text(text.replace(line, ''))
    table = PdsTable(label)
    assert table.row_bytes is None
    assert list(table.column_values['Count']) == [1, 2]
