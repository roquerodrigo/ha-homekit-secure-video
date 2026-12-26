"""How a class that knows nothing about the config entry gets its tasks."""

import asyncio
from collections.abc import Callable, Coroutine

# Takes what to run and a name. Whoever provides it owns the tasks: the entry
# cancels the ones that are left when it is unloaded.
type TaskFactory = Callable[[Coroutine[None, None, None], str], asyncio.Task[None]]
