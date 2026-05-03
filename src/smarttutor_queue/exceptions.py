class QueueError(Exception):
    pass


class QueueClosedError(QueueError):
    pass


class QueueOverflowError(QueueError):
    pass


class TaskNotFoundError(QueueError):
    pass
