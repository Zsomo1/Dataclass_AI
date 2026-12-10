class ColumnLink:
    """Helper returned by RecordLoader.link(column)."""

    def __init__(self, column, mapping):
        self._column = column
        self._mapping = mapping

    def into(self, field_name):
        self._mapping[field_name] = self._column
