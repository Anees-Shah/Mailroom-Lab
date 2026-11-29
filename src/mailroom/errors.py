"""Errors that stop everything: a user's mistake with a whole file, said in one plain sentence."""


class DataFileError(Exception):
    """No row can be read: the file is missing, or its columns are wrong."""
