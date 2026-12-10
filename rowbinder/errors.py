class FieldParseError(Exception):
    """Raised when a CSV value cannot be validated or converted."""

    def __init__(self, error, line_number):
        self.error = error
        self.line_number = line_number
        super().__init__(error, line_number)

    def __str__(self):
        return f'{self.error} [Line: {self.line_number}]'
