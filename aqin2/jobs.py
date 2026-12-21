"""Local jobs. Costs are integer minor units. External steps must support lookup by idempotency key."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import time
from uuid import uuid4

from .coordination import transaction


@dataclass(frozen=True)
class Step:
    name: str
    run: object
    estimate: int = 0
    lookup: object = None


class JobCenter:
    def __init__(self, project, *, project_limit=None, single_limit=None, workers=1):
        self.project=project
        self.pool=ThreadPoolExecutor(max_workers=workers,thread_name_prefix="aqin")
        self.steps={}
        self.futures={}
        with transaction(project) as db:
            db.execute("CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, data TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS limits(id INTEGER PRIMARY KEY, total INTEGER, single INTEGER)")
            if not db.execute("SELECT * FROM limits").fetchone():
                if project_limit is None:
                    from .storage import verified
                    project_limit=verified(project.path.parents[1]/"workspace.json").get("defaultBudget") or 0
                if single_limit is None:
                    single_limit=project_limit
                if not all(type(v) is int and v>=0 for v in (project_limit,single_limit)):
                    raise ValueError("invalid budget")
                db.execute("INSERT INTO limits VALUES(1,?,?)",(project_limit,single_limit))

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.pool.shutdown(wait=True)

    def directory(self,jid):
        if not isinstance(jid,str) or len(jid)!=32 or any(c not in "0123456789abcdef" for c in jid):
            raise ValueError("invalid job id")
        return self.project.path/".aqin"/"jobs"/jid

    @staticmethod
    def _load(db,jid):
        row=db.execute("SELECT data FROM jobs WHERE id=?",(jid,)).fetchone()
        if not row:
            raise KeyError(jid)
        return json.loads(row["data"])

    @staticmethod
    def _save(db,row):
        db.execute("INSERT OR REPLACE INTO jobs VALUES(?,?)",
                   (row["id"],json.dumps(row,ensure_ascii=False,allow_nan=False)))

    @staticmethod
    def _exposure(db):
        return sum(r["actual"]+r["reserved"] for r in
                   (json.loads(x[0]) for x in db.execute("SELECT data FROM jobs")))

    @staticmethod
    def _repairs(db):
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='repairs'").fetchone():
            return db.execute("SELECT COALESCE(SUM(spent),0) FROM repairs").fetchone()[0]
        return 0

    def submit(self,steps,*,metadata=None):
        steps=tuple(steps)
        if not steps or len({s.name for s in steps})!=len(steps):
            raise ValueError("distinct steps required")
        for step in steps:
            if type(step.estimate) is not int or step.estimate<0 or (step.estimate and not step.lookup):
                raise ValueError("billable step needs budget and status lookup")
        total=sum(s.estimate for s in steps)
        jid=uuid4().hex
        with transaction(self.project) as db:
            limits=db.execute("SELECT * FROM limits").fetchone()
            if total and (total>limits["single"] or total+self._exposure(db)+self._repairs(db)>limits["total"]):
                raise ValueError("budget-limit")
            self.directory(jid).mkdir(parents=True)
            self._save(db,dict(id=jid,status="queued",completed={},actual=0,reserved=total,
                               estimated=total,active=None,progress=0,error=None,metadata=metadata or {},
                               steps=[s.name for s in steps],usage={},submittedAt=time.time(),elapsedSeconds=0))
        self.steps[jid]=steps
        self.futures[jid]=self.pool.submit(self._execute,jid)
        return jid

    def status(self,jid):
        with transaction(self.project) as db:
            row=self._load(db,jid)
        if row["status"]=="running" and row["active"]=="capture":
            try:
                done=int((self.directory(jid)/"frames").read_text(encoding="utf-8"))
                row["framesCompleted"]=done
                row["progress"]+=min(1,done/row["metadata"]["frames"])/len(row["steps"])
            except (OSError,ValueError,KeyError):
                pass
        return row

    def wait(self,jid,timeout=None):
        self.futures[jid].result(timeout)
        return self.status(jid)

    def cancel(self,jid):
        with transaction(self.project) as db:
            row=self._load(db,jid)
            if row["status"] in ("running","queued"):
                (self.directory(jid)/"cancel").touch()
                row["status"]="cancelling" if row["active"] else "cancelled"
                if not row["active"]:
                    row["reserved"]=0
                self._save(db,row)
        return row

    def retry(self,jid):
        # The active paid step is reconciled inside the worker before any new call.
        if not self.futures[jid].done():
            if self.status(jid)["status"]!="cancelled":
                raise ValueError("not retryable")
            if not self.futures[jid].cancel():
                self.futures[jid].result()
        with transaction(self.project) as db:
            row=self._load(db,jid)
            if row["status"] not in ("failed","cancelled"):
                raise ValueError("not retryable")
            remaining=sum(s.estimate for s in self.steps[jid] if s.name not in row["completed"])
            limits=db.execute("SELECT * FROM limits").fetchone()
            if remaining and (self._exposure(db)+self._repairs(db)-row["reserved"]+remaining>limits["total"]
                    or row["actual"]+remaining>limits["single"]):
                raise ValueError("budget-limit")
            (self.directory(jid)/"cancel").unlink(missing_ok=True)
            (self.directory(jid)/"frames").unlink(missing_ok=True)
            row.update(status="queued",reserved=remaining,error=None)
            self._save(db,row)
        self.futures[jid]=self.pool.submit(self._execute,jid)
        return jid

    def _execute(self,jid):
        cancel=self.directory(jid)/"cancel"
        for step in self.steps[jid]:
            started=time.monotonic()
            with transaction(self.project) as db:
                row=self._load(db,jid)
                if cancel.exists():
                    row.update(status="cancelled",reserved=0)
                    self._save(db,row)
                    return
                if step.name in row["completed"]:
                    continue
                row.update(status="running",active=step.name)
                self._save(db,row)
            try:
                key=jid+"/"+step.name
                # lookup returns False only for confirmed absence, None for unresolved.
                answer=step.lookup(key) if step.lookup else False
                if answer is None:
                    raise ValueError("provider-status-unknown")
                if answer is False:
                    if cancel.exists():
                        with transaction(self.project) as db:
                            row=self._load(db,jid)
                            row.update(status="cancelled",reserved=0,active=None)
                            self._save(db,row)
                        return
                    answer=step.run(key,row["completed"])
                value,cost=answer if step.estimate else (answer,0)
                if type(cost) is not int or cost<0:
                    raise ValueError("invalid cost")
                with transaction(self.project) as db:
                    row=self._load(db,jid)
                    row["actual"]+=cost
                    row["elapsedSeconds"]+=time.monotonic()-started
                    row["usage"][step.name]=dict(estimate=step.estimate,actual=cost,key=key)
                    row["reserved"]-=step.estimate
                    row["completed"][step.name]=value
                    row["progress"]=len(row["completed"])/len(row["steps"])
                    row["active"]=None
                    if cost>step.estimate:
                        row.update(status="over-budget",reserved=0,error="provider exceeded reservation")
                    elif row["progress"]==1:
                        row.update(status="completed")
                    elif cancel.exists():
                        row.update(status="cancelled",reserved=0)
                    self._save(db,row)
                    if row["status"]!="running":
                        return
            except Exception as exc:
                with transaction(self.project) as db:
                    row=self._load(db,jid)
                    row["elapsedSeconds"]+=time.monotonic()-started
                    row.update(status="cancelled" if cancel.exists() else "failed",
                               error=str(exc)[-600:],reserved=step.estimate,active=None)
                    self._save(db,row)
                return
