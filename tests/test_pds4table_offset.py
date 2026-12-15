################################################################################
# Tests for locating a PDS4 table by its offset
################################################################################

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
    """Copy the Uranus index and its label into tmp_path, replacing `old` with `new` in
    the label; return the copied label's path."""

    text = _LABEL.read_text()
    assert old in text
    label = tmp_path / _LABEL.name
    label.write_text(text.replace(old, new))
    shutil.copy(_TABLE, tmp_path / _TABLE.name)
    return label


def test_table_read_from_its_offset_when_the_header_disagrees(tmp_path: Path) -> None:
    # The header claims more bytes than precede the table; the table's offset wins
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
    # A header that starts after byte 0 still ends where the table starts
    label = _copy_label(tmp_path, _HEADER,
                        _HEADER.replace('>0<', '>353<').replace('1353', '1000'))
    assert PdsTable(label).header_bytes == 1353


def test_table_offset_without_a_header(tmp_path: Path) -> None:
    header_start = _LABEL.read_text().index('<Header>')
    header_end = _LABEL.read_text().index('</Header>') + len('</Header>')
    header = _LABEL.read_text()[header_start:header_end]
    label = _copy_label(tmp_path, header, '')
    assert PdsTable(label).header_bytes == 1353


@pytest.mark.parametrize('offset', ['', '<offset unit="byte">many</offset>',
                                    '<offset unit="byte"></offset>'],
                         ids=['missing', 'not_a_number', 'empty'])
def test_missing_or_bad_table_offset(tmp_path: Path, offset: str) -> None:
    label = _copy_label(tmp_path, _TABLE_OFFSET, '<Table_Character>\n' + offset)
    with pytest.raises(ValueError, match=r'Missing or bad "offset" element for '
                                         r'"uranus_occultations_index\.tab"'):
        PdsTable(label)


def test_negative_table_offset(tmp_path: Path) -> None:
    label = _copy_label(tmp_path, _TABLE_OFFSET,
                        _TABLE_OFFSET.replace('>1353<', '>-10<'))
    with pytest.raises(ValueError, match=r'Negative "offset" element \(-10\) for '
                                         r'"uranus_occultations_index\.tab"'):
        PdsTable(label)


def test_header_without_a_length_is_not_compared(tmp_path: Path) -> None:
    # Without object_length there is nothing to compare; the table offset still applies
    label = _copy_label(tmp_path, '            <object_length unit="byte">1353</object_length>\n',
                        '')
    assert PdsTable(label).header_bytes == 1353
