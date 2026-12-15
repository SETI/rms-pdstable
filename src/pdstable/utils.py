##########################################################################################
# pdstable/utils.py
# Utility functions for pdstable
##########################################################################################
import julian

import numpy as np


# This is an exhaustive tuple of string-like types
STRING_TYPES = (str, bytes, bytearray, np.str_, np.bytes_)

_PDS4_LBL_EXTENSIONS = {'.xml', '.lblx'}


def is_pds4_label(label_name):
    """Check if the given label is a PDS4 label.

    Parameters:
        label_name (str | Path | FCPath): The name of the label file to check.

    Returns:
        bool: True if the label is a PDS4 label, False otherwise.
    """

    label_name = str(label_name)
    return any(label_name.endswith(ext) for ext in _PDS4_LBL_EXTENSIONS)


# Needed because the default value of strip is False
def tai_from_iso(string):
    """Convert ISO time string to TAI seconds.

    Parameters:
        string (str): The ISO time string to convert.

    Returns:
        float: The time in TAI seconds.
    """
    return julian.tai_from_iso(string, strip=True)


def int_from_base2(string):
    """Convert a base-2 string to an integer.

    Parameters:
        string (str): The base-2 string to convert.

    Returns:
        int: The integer value.
    """
    return int(string, 2)


def int_from_base8(string):
    """Convert a base-8 string to an integer.

    Parameters:
        string (str): The base-8 string to convert.

    Returns:
        int: The integer value.
    """
    return int(string, 8)


def int_from_base16(string):
    """Convert a base-16 string to an integer.

    Parameters:
        string (str): The base-16 string to convert.

    Returns:
        int: The integer value.
    """
    return int(string, 16)


def string_collapsed(s):
    """Collapse a string by removing whitespace and converting to lowercase.

    Parameters:
        s (str): The string to collapse.

    Returns:
        str: The collapsed string.
    """
    return s.strip()


def lowercase_value(value):
    """Convert a table value to lower case.

    Handles strings and tuples; leaves ints and floats unchanged.

    Parameters:
        value (Any): The value to convert to lowercase. Can be a string, tuple, numpy
            array, or other type.

    Returns:
        Any: The value converted to lowercase where applicable. Strings are converted to
        lowercase, tuples have their string elements converted to lowercase, numpy arrays
        have their string elements converted to lowercase, and other types are returned
        unchanged.
    """

    if isinstance(value, str):
        value_lc = value.lower()
    elif isinstance(value, tuple):
        value_lc = []
        for item in value:
            if isinstance(item, str):
                value_lc.append(item.lower())
            else:
                value_lc.append(item)
        value_lc = tuple(value_lc)
    elif isinstance(value, np.ndarray):
        value_lc = value.copy()
        for k, val in enumerate(value):
            if isinstance(val, STRING_TYPES):
                value_lc[k] = str(val).lower()
    else:
        value_lc = value

    return value_lc


def split_delimited_record(record, delimiter):
    """Split one record of a delimited table into its field values.

    The record follows the delimiter-separated value format of PDS4 delimited tables:

    * Fields are separated by `delimiter`; the record delimiter at its end, ``<CR><LF>``
      or ``<LF>``, if present, is not part of the last field.
    * A field may be bracketed by a pair of double quotes, which must be its first and
      last characters. The quotes are not part of the value, and everything between
      them is literal, including the field delimiter and leading or trailing spaces.
      ``""`` is an empty value.
    * Outside such a pair, a double quote is an ordinary character, and leading and
      trailing spaces are part of the value.

    Parameters:
        record (bytes): One record of the table file.
        delimiter (bytes): The field delimiter.

    Returns:
        list[bytes]: The field values, in order.
    """

    record = record.rstrip(b'\r\n')
    if b'"' not in record:
        return record.split(delimiter)

    fields = []
    start = 0
    while True:
        if record.startswith(b'"', start):
            # The closing quote is the next one that ends the field
            close = record.find(b'"', start + 1)
            while close != -1:
                after = close + 1
                if after == len(record) or record.startswith(delimiter, after):
                    break
                close = record.find(b'"', after)
            if close == -1:
                # No quote ends a field anywhere in the rest of the record, so no later
                # field can be quoted either; the rest splits plainly
                fields.extend(record[start:].split(delimiter))
                return fields
            fields.append(record[start + 1:close])
            if after == len(record):
                return fields
            start = after + len(delimiter)
            continue

        end = record.find(delimiter, start)
        if end == -1:
            fields.append(record[start:])
            return fields
        fields.append(record[start:end])
        start = end + len(delimiter)
