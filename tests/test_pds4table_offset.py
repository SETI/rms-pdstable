"""Tests for locating a PDS4 table by its offset and checking the header against it."""

from pathlib import Path
import shutil

import pytest

from pdstable import PdsTable


_LABEL = Path('test_files/uranus_occultations_index.xml')
_TABLE = Path('test_files/uranus_occultations_index.tab')
_HEADER = ('<Header>\n            <offset unit="byte">0</offset>\n'
           '            <object_length unit="byte">1353</object_length>')
_TABLE_OFFSET = '<Table_Character>\n            <offset unit="byte">1353</offset>'


def _copy_label(tmp_path: Path, old: str, new: str) -> Path:
    """Copy the Uranus index and its label into tmp_path, editing the label.

    Parameters:
        tmp_path: The directory to copy the label and table into.
        old: Text that must occur in the label.
        new: The text that replaces `old`.

    Returns:
        The path of the copied label.
    """

    text = _LABEL.read_text()
    assert old in text
    label = tmp_path / _LABEL.name
    label.write_text(text.replace(old, new))
    shutil.copy(_TABLE, tmp_path / _TABLE.name)
    return label


def test_table_read_from_its_offset_when_the_header_disagrees(tmp_path: Path) -> None:
    """A header longer than the table's offset warns, and the table is read from it."""
    label = _copy_label(tmp_path, _HEADER, _HEADER.replace('1353', '1400'))
    with pytest.warns(UserWarning, match=r'Header of uranus_occultations_index\.tab ends '
                                         r'at byte 1400, but its table starts at byte '
                                         r'1353; reading the table from byte 1353'):
        table = PdsTable(label)
    expected = PdsTable(_LABEL)
    assert table.header_bytes == 1353
    assert list(table.column_values['LID'][:3]) == \
        list(expected.column_values['LID'][:3])


def test_header_with_an_offset_that_ends_at_the_table(tmp_path: Path) -> None:
    """A header that starts after byte 0 and ends at the table is accepted silently."""
    label = _copy_label(tmp_path, _HEADER,
                        _HEADER.replace('>0<', '>353<').replace('1353', '1000'))
    assert PdsTable(label).header_bytes == 1353


def test_table_offset_without_a_header(tmp_path: Path) -> None:
    """Without a Header element, the table's rows are read from its offset."""
    header_start = _LABEL.read_text().index('<Header>')
    header_end = _LABEL.read_text().index('</Header>') + len('</Header>')
    header = _LABEL.read_text()[header_start:header_end]
    label = _copy_label(tmp_path, header, '')
    table = PdsTable(label)
    expected = PdsTable(_LABEL)
    assert table.header_bytes == 1353
    assert list(table.column_values['LID'][:3]) == \
        list(expected.column_values['LID'][:3])


@pytest.mark.parametrize('offset', ['', '<offset unit="byte">many</offset>',
                                    '<offset unit="byte"></offset>'],
                         ids=['missing', 'not_a_number', 'empty'])
def test_missing_or_bad_table_offset(tmp_path: Path, offset: str) -> None:
    """A missing, empty or non-numeric table offset raises ValueError naming the files."""
    label = _copy_label(tmp_path, _TABLE_OFFSET, '<Table_Character>\n' + offset)
    with pytest.raises(ValueError, match=r'Missing or bad "offset" element for '
                                         r'"uranus_occultations_index\.tab" in '
                                         r'".*uranus_occultations_index\.xml"$'):
        PdsTable(label)


def test_negative_table_offset(tmp_path: Path) -> None:
    """A negative table offset raises ValueError naming the value and the files."""
    label = _copy_label(tmp_path, _TABLE_OFFSET,
                        _TABLE_OFFSET.replace('>1353<', '>-10<'))
    with pytest.raises(ValueError, match=r'Negative "offset" element \(-10\) for '
                                         r'"uranus_occultations_index\.tab" in '
                                         r'".*uranus_occultations_index\.xml"$'):
        PdsTable(label)


def test_header_without_a_length_is_not_compared(tmp_path: Path) -> None:
    """A header with no object_length is not compared; the table offset still applies."""
    label = _copy_label(tmp_path, '            <object_length unit="byte">1353</object_length>\n',
                        '')
    assert PdsTable(label).header_bytes == 1353
