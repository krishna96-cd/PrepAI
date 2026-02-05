"""Scenario

You’re building a mini async workflow engine that executes multiple tasks concurrently,
validates their configuration and results using Pydantic, and handles graceful cancellation if one task fails.

Each task is defined by a TaskConfig and executed by a coroutine.
If any task fails validation or runtime execution, the orchestrator should:
    •    Cancel all remaining tasks.
    •    Collect the results of successful ones.
    •    Return a structured summary. """


from __future__ import annotations
import asyncio
import logging
import math
from typing import Any, Dict, Generic, List, Optional, TypeVar, Callable
from pydantic import BaseModel, Field, ValidationError, ConfigDict

TConfig = TypeVar("TConfig", bound=BaseModel)
TResult = TypeVar("TResult", bound=BaseModel)

class TaskConfig(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(..., min_length=1)

class TaskResult(BaseModel):
    duration: float
    output: Any

class WorkflowSummary(BaseModel):
    success: Dict[str, TaskResult]
    failed: Optional[str] = None
    error: Optional[str] = None

class ConcurrentTaskOrchestrator(Generic[TConfig, TResult]):
    def __init__(self,max_concurrent:int=5,timeout:float=3.0):
        self._tasks: List[asyncio.Task] = []
        self._sem=asyncio.Semaphore(max_concurrent)
        logging.basicConfig(level=logging.INFO)
        self.logger=logging.getLogger(__name__)
        self.max_concurrent=max_concurrent
        self.timeout=timeout

    async def run_tasks(
        self,
        tasks: Dict[str, tuple[TConfig, Callable[[TConfig], TResult]]]
    ) -> WorkflowSummary:
        results: Dict[str, TaskResult] = {}
        all_task_names=list(tasks.keys())
        total_batches=math.ceil(len(all_task_names)/self.max_concurrent)
        try:
            self.logger.info(f"starting workflow with {len(tasks)} tasks (max {self.max_concurrent})")
            for batch_num in range(total_batches):
                start=batch_num*self.max_concurrent
                end=start+self.max_concurrent
                batch_names=all_task_names[start:end]
                self.logger.info(f"Processing Batch {batch_num+1} : {batch_names}")

            for name in batch_names:
                cfg,coro=tasks[name]
                cfg = cfg.__class__(**cfg.model_dump())
                task = asyncio.create_task(self._run_task(name, cfg, coro))
                self._tasks.append(task)


            done, pending = await asyncio.wait(self._tasks, return_when=asyncio.FIRST_EXCEPTION)

            for t in done:
                if t.exception():
                    # Cancel pending
                    for p in pending:
                        p.cancel()
                    raise t.exception()
                name, result = t.result()
                results[name] = result

            return WorkflowSummary(success=results)

        except Exception as e:
            return WorkflowSummary(success=results, failed=name, error=str(e))

    async def _run_task(
        self,
        name: str,
        cfg: TConfig,
        coro: Callable[[TConfig], TResult],
    ) -> tuple[str, TResult]:
        import time
        async with self._sem:
            self.logger.info(f"Processing task :'{name}'")
            start = time.perf_counter()
            try:
                res = await asyncio.wait_for(coro(cfg),timeout=self.timeout)
                duration = time.perf_counter() - start
                self.logger.info(f"Task {name} finished in {duration:2f}s")
                return name, TaskResult(duration=duration, output=res)
            except asyncio.TimeoutError:
                self.logger.error(f"Task '{name}' timedout")

