from threading import Event
import unittest
from aqin2.tests.fixture import build
from aqin2.jobs import JobCenter, Step


class Jobs(unittest.TestCase):
    def setUp(self):
        self.project,_=build(self)

    def test_reservation_queue_cancel_and_continue(self):
        entered,release=Event(),Event()
        calls=[]
        def hold(key,done):
            entered.set()
            release.wait(5)
            return "saved"
        with JobCenter(self.project,project_limit=10,single_limit=8) as jobs:
            charge=Step("generate",lambda key,done:("answer",5),7,lambda key:False)
            with self.assertRaisesRegex(ValueError,"budget-limit"):
                jobs.submit([charge,Step("extra",None,2,lambda k:False)])
            jid=jobs.submit([Step("first",lambda k,d:calls.append(k)),Step("hold",hold),charge])
            self.assertTrue(entered.wait(4))
            self.assertEqual(jobs.status(jid)["progress"],1/3)
            with self.assertRaisesRegex(ValueError,"budget-limit"):
                jobs.submit([charge])
            other=jobs.submit([Step("local",lambda k,d:calls.append(k))])
            self.assertEqual(jobs.status(other)["status"],"queued")
            jobs.cancel(other)
            jobs.cancel(jid)
            release.set()
            self.assertEqual(jobs.wait(other)["status"],"cancelled")
            row=jobs.wait(jid)
            self.assertEqual((row["status"],row["completed"]["hold"],row["reserved"]),("cancelled","saved",0))
            result=jobs.wait(jobs.retry(jid))
            self.assertEqual((result["status"],result["actual"],len(calls)),("completed",5,1))
            self.assertEqual(result["usage"]["generate"]["actual"],5)
        with JobCenter(self.project) as other:
            self.assertEqual(other.status(jid)["actual"],5)
            with self.assertRaisesRegex(ValueError,"budget-limit"):
                other.submit([charge])

    def test_timeout_reconcile_no_rebilling(self):
        charges={}
        looked=[]
        def submit(key,done):
            self.assertNotIn(key,charges)
            charges[key]=("recovered",4)
            raise TimeoutError("unknown")
        def lookup(key):
            looked.append(key)
            return None if len(looked)==2 else charges.get(key,False)
        with JobCenter(self.project,project_limit=6) as jobs:
            jid=jobs.submit([Step("ai",submit,6,lookup)])
            self.assertEqual(jobs.wait(jid)["status"],"failed")
            unknown=jobs.wait(jobs.retry(jid))
            self.assertEqual((unknown["reserved"],unknown["error"]),(6,"provider-status-unknown"))
            result=jobs.wait(jobs.retry(jid))
            self.assertEqual(result["completed"],{"ai":"recovered"})
            self.assertEqual((len(charges),len(looked),result["actual"],result["reserved"]),(1,3,4,0))

    def test_unexpected_cost_stops_following(self):
        with JobCenter(self.project,project_limit=5) as jobs:
            jid=jobs.submit([Step("over",lambda k,d:("ok",6),5,lambda k:False),Step("no",None)])
            result=jobs.wait(jid)
            self.assertEqual((result["status"],result["actual"]),("over-budget",6))
            self.assertNotIn("no",result["completed"])
