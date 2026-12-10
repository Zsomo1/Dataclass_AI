def date_pattern(pattern):
    """Set the default `strptime` pattern for all datetime fields of a class."""
    if not pattern or not isinstance(pattern, str):
        raise ValueError('Invalid value provided for the date_pattern decorator.')

    def decorator(cls):
        cls.__date_pattern__ = pattern
        return cls

    return decorator


def allow_blank(cls=None):
    """Allow whitespace-only values in all str fields of a class.

    Usable both as ``@allow_blank`` and ``@allow_blank()``.
    """

    def decorator(target):
        target.__allow_blank__ = True
        return target

    if cls is None:
        return decorator
    return decorator(cls)
