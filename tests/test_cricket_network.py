import asyncio
import unittest
from dataclasses import replace
from types import SimpleNamespace

from modules.cricket_network import (
    Application, Binding, CricketNetwork, ActionIntent, system_advisor,
    protocol_evidence, studio_action_catalog,
)


class NetworkTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = 1.0
        self.binding = Binding("b", "person", "cricket", "session",
                               Application.CONSCIENCE, "assignment", "r1", 10)
        self.calls = []

    def resolve(self, actor, binding_id):
        return self.binding if actor == "person" and binding_id == "b" else None

    async def context(self, binding, question):
        return {"local_answer": "Open the camera menu.", "source_ids": ["manual"]}

    def network(self, **kw):
        return CricketNetwork(resolve=self.resolve,
            context=kw.pop("context", self.context), clock=lambda:self.now, **kw)

    async def test_local_guidance(self):
        async def unexpected(prompt):
            self.fail("local answer should not consult model")
        answer = await self.network(advise=unexpected).consult("person","b","camera")
        self.assertEqual(answer.status,"local_guidance")
        self.assertEqual(answer.source_ids,("manual",))

    async def test_all_applications_share_consultation(self):
        for app in Application:
            self.binding = replace(self.binding, application=app)
            answer = await self.network().consult("person","b","camera")
            self.assertEqual(answer.status,"local_guidance")

    async def test_wrong_identity(self):
        with self.assertRaises(PermissionError):
            await self.network().consult("stranger","b","camera")

    async def test_expired_binding(self):
        self.now = 10
        with self.assertRaises(PermissionError):
            await self.network().consult("person","b","camera")

    async def test_revision_changes_during_advice(self):
        async def ctx(binding,question):
            return {"advisor_context":{"cue":"turn"}}
        async def advice(prompt):
            self.binding = replace(self.binding, revision="r2")
            return "wide shot"
        with self.assertRaises(PermissionError):
            await self.network(context=ctx,advise=advice).consult("person","b","camera")

    async def test_no_exportable_context(self):
        async def ctx(binding,question):
            return {"private":"not for advisor"}
        async def advice(prompt):
            self.fail("private context must not be passed")
        result = await self.network(context=ctx,advise=advice).consult("person","b","camera")
        self.assertEqual(result.status,"advisor_context_not_authorized")

    async def test_timeout(self):
        async def ctx(binding,question):
            await asyncio.sleep(1)
        result = await self.network(context=ctx,timeout=.01).consult("person","b","camera")
        self.assertEqual(result.status,"timeout")

    async def test_provider_failure(self):
        async def ctx(binding,question):
            raise RuntimeError("private internal detail")
        result = await self.network(context=ctx).consult("person","b","camera")
        self.assertEqual(result.status,"context_or_advisor_unavailable")
        self.assertEqual(result.text,"")

    async def test_explicit_action_is_relayed(self):
        async def dispatch(binding,intent):
            self.calls.append((binding,intent))
            return {"status":"accepted","request_id":intent.request_id}
        intent = ActionIntent.from_payload("camera.switch.preview",{"source_id":"cam1"},"req")
        result = await self.network(action_gate=lambda b,i:True,dispatch=dispatch).request_action("person","b",intent)
        self.assertEqual(result["request_id"],"req")
        self.assertEqual(len(self.calls),1)

    async def test_denied_action_never_dispatched(self):
        async def dispatch(binding,intent):
            self.fail("denied action dispatched")
        intent = ActionIntent.from_payload("camera.cut",{},"req")
        with self.assertRaises(PermissionError):
            await self.network(action_gate=lambda b,i:False,dispatch=dispatch).request_action("person","b",intent)

    async def test_advice_never_executes(self):
        async def ctx(binding,question):
            return {"advisor_context":{"cue":"turn"}}
        async def advice(prompt):
            return '{"action_id":"camera.cut"}'
        async def dispatch(binding,intent):
            self.fail("advice executed")
        result = await self.network(context=ctx,advise=advice,
              action_gate=lambda b,i:True,dispatch=dispatch).consult("person","b","camera")
        self.assertEqual(result.status,"advisory")

    async def test_override_rejected(self):
        with self.assertRaises(ValueError):
            ActionIntent.from_payload("recording.start",{"host_override":True},"req")

    async def test_catalog_filtered(self):
        manifest = [{"action_id":"audio.status","safety":"safe"},
                    {"action_id":"audio.stop_all","safety":"safe"}]
        result = studio_action_catalog(self.binding,manifest=manifest,
                  permits=lambda b,a:a["action_id"]=="audio.status")
        self.assertEqual([a["action_id"] for a in result],["audio.status"])

    async def test_protocol_filter(self):
        class Memory:
            async def get_protocols(self,**kwargs):
                return [SimpleNamespace(id=1,topic="manual",content="ok"),
                        SimpleNamespace(id=2,topic="private",content="secret")]
        result = await protocol_evidence(Memory(),"camera",permits=lambda row:row.id==1)
        self.assertEqual(result,({"id":"1","topic":"manual","content":"ok"},))

    async def test_inference_adapter(self):
        class Inference:
            async def generate_text(self,prompt,**kwargs):
                return {"text":"wide", "error":None}
        self.assertEqual(await system_advisor(Inference())("camera"),"wide")


if __name__ == "__main__":
    unittest.main()
