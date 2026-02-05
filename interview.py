import asyncio
import random

from pydantic import Field, BaseModel

from test import TaskConfig, ConcurrentTaskOrchestrator


class CustomTaskConfig(TaskConfig):
    a:int
    b:int

class CustomTaskResult(BaseModel):
    sum:int

async def add_task(cfg:CustomTaskConfig)->CustomTaskResult:
    delay=random.uniform(0.1,5.0)
    await asyncio.sleep(delay)
    if cfg.a<0 or cfg.b<0:
        raise ValueError("Negative Numbers not allowed")
    return CustomTaskResult(sum=cfg.a+cfg.b)

async def run_add_workflow():
    orchestrator=ConcurrentTaskOrchestrator[CustomTaskConfig,CustomTaskResult](max_concurrent=5)
    tasks={
        "case1":(CustomTaskConfig(name="case1",a=3,b=4),add_task),
        "case3": (CustomTaskConfig(name="case3", a=3, b=4), add_task),
        "case2": (CustomTaskConfig(name="case2", a=20, b=40), add_task),
        "case4": (CustomTaskConfig(name="case4", a=12, b=4), add_task),
        "case5": (CustomTaskConfig(name="case5", a=12, b=4), add_task),
        "case6": (CustomTaskConfig(name="case6", a=12, b=4), add_task),
        "case7": (CustomTaskConfig(name="case7", a=12, b=4), add_task),
        "case8": (CustomTaskConfig(name="case8", a=12, b=4), add_task),
        "case9": (CustomTaskConfig(name="case9", a=12, b=4), add_task),
        "case10": (CustomTaskConfig(name="case10", a=12, b=4), add_task),
        "case11": (CustomTaskConfig(name="case11", a=12, b=4), add_task),
        "case12": (CustomTaskConfig(name="case12", a=12, b=4), add_task),
        "case13": (CustomTaskConfig(name="case13", a=12, b=4), add_task),
        "case14": (CustomTaskConfig(name="case14", a=12, b=4), add_task),
        "case15": (CustomTaskConfig(name="case15", a=12, b=4), add_task),
        "case16": (CustomTaskConfig(name="case16", a=12, b=4), add_task),
        "case17": (CustomTaskConfig(name="case17", a=12, b=4), add_task),
        "case18": (CustomTaskConfig(name="case18", a=12, b=4), add_task),
        "case19": (CustomTaskConfig(name="case19", a=12, b=4), add_task),
        "case20": (CustomTaskConfig(name="case20", a=12, b=4), add_task),

    }
    res=await orchestrator.run_tasks(tasks)
    print(res.model_dump_json(indent=3))


if __name__=="__main__":
    import  asyncio
    asyncio.run(run_add_workflow())