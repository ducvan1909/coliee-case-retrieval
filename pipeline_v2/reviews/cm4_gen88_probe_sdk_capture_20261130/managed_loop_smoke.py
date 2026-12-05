"""Offline real Modal managed-loop/PIPE integration, all router IO is fake."""
from modal._utils.async_utils import synchronizer
from pipeline_v2.reviews.cm4_gen88_state_audit_20261130.cpu_source_probe import sdk_exec_capture
from pipeline_v2.reviews.cm4_gen88_state_audit_20261130.test_sdk_exec_streams import FakeRouter


def main():
    router=FakeRouter(stdout=b'known stdout',stderr=b'known stderr',exit_code=7)
    async def client_factory():return object()
    async def router_factory(client,container):return router
    result=synchronizer.create_blocking(sdk_exec_capture)('ta-offline','print("fixture")',
        client_factory=client_factory,router_factory=router_factory,timeout_seconds=2)
    assert result['stdout']==b'known stdout'and result['stderr']==b'known stderr'
    assert result['exit_code']==7 and result['stream_complete']=={'stdout':True,'stderr':True}
    assert result['phase']=='captured'and result['error_type']is None
    assert router.delivered_after_wait==[True,True]
    print('PASS_REAL_MODAL_MANAGED_LOOP_AND_PIPE_FAKE_ROUTER_ZERO_REMOTE_CALLS')


if __name__=='__main__':main()
