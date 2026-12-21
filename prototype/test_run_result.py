import copy
import unittest
from datetime import datetime, timezone
from run_result import inspect_run, REPO_ID, WORKFLOW_ID, WORKFLOW_PATH, WEB, ARTIFACT_NAME

RUN=50873452062
COMMIT="f3c3ba5cd9d72df974cf0179a3746332c539733e"
NOW=datetime(2026,12,22,tzinfo=timezone.utc)
# Shape and metadata observed in the existing successful run, not new builds.
class RunResultTests(unittest.TestCase):
    def setUp(self):
        self.run=dict(id=RUN,repository={"id":REPO_ID},head_repository={"id":REPO_ID},
            workflow_id=WORKFLOW_ID,path=WORKFLOW_PATH,event="workflow_dispatch",
            head_sha=COMMIT,head_branch="main",run_attempt=1,html_url=WEB+str(RUN),
            status="completed",conclusion="success")
        self.art=dict(id=17470340318,name=ARTIFACT_NAME,size_in_bytes=79800252,
            expired=False,expires_at="2026-12-28T18:51:04Z",
            digest="sha256:d0e4223efba4ae4112a7842b4e5ab39beb200064ab12ce857848c0db44aacdaa",
            workflow_run=dict(id=RUN,repository_id=REPO_ID,head_repository_id=REPO_ID,
                              head_sha=COMMIT,head_branch="main"))
        self.rows=[self.art,dict(self.art,name="locked-resource-transfer",id=17469381253)]
        self.calls=[]
    def read(self,run_id,artifacts=False):
        self.calls.append((run_id,artifacts))
        return {"total_count":len(self.rows),"artifacts":self.rows} if artifacts else self.run
    def result(self,now=NOW):
        return inspect_run(self.read,RUN,COMMIT,"main",now)
    def test_live_shape_and_only_firmware(self):
        result=self.result()
        self.assertEqual(result["state"],"artifact-listed")
        self.assertEqual(result["artifact"]["id"],"17470340318")
        self.assertEqual(result["artifact"]["url"],WEB+str(RUN)+"/artifacts/17470340318")
        self.assertNotIn("locked-resource-transfer",str(result))
        self.assertEqual(self.calls,[(RUN,False),(RUN,True)])
    def test_mismatched_source_and_rerun(self):
        for k,v in (("head_sha","a"*40),("head_branch","wrong"),("run_attempt",2),
                    ("workflow_id",1),("event","pull_request"),("id",1),
                    ("repository",{"id":1}),("html_url","https://evil.invalid")):
            original=self.run.copy()
            self.run[k]=v
            self.calls=[]
            self.assertEqual(self.result(),{"state":"unknown","artifact":None})
            self.assertEqual(self.calls,[(RUN,False)])
            self.run=original
    def test_running_and_failure_never_fetch_artifacts(self):
        for status,conclusion,want in (("queued",None,"queued"),("in_progress",None,"running"),
                 ("completed","failure","failed"),("completed","cancelled","failed")):
            self.run.update(status=status,conclusion=conclusion)
            self.calls=[]
            self.assertEqual(self.result()["state"],want)
            self.assertEqual(self.calls,[(RUN,False)])
    def test_expired_missing_duplicate_bad_digest(self):
        self.assertEqual(self.result(datetime(2026,12,29,tzinfo=timezone.utc))["state"],"expired")
        self.art["expired"]=True
        self.assertEqual(self.result()["state"],"expired")
        self.art["expired"]=False
        for rows in ([],[dict(self.art,name="locked-resource-transfer")],
                     [self.art,self.art],[dict(self.art,digest=None)],
                     [dict(self.art,workflow_run=dict(self.art["workflow_run"],id=1))]):
            self.rows=rows
            self.assertEqual(self.result(),{"state":"success-no-artifact","artifact":None})
    def test_provider_failure_closed(self):
        def unavailable(*a,**kw):
            raise TimeoutError("must not leak")
        self.assertEqual(inspect_run(unavailable,RUN,COMMIT,"main",NOW),
                         {"state":"unknown","artifact":None})

if __name__=="__main__":
    unittest.main()
