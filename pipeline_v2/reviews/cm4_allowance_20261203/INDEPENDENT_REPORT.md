# Independent allowance verification

Final command: `.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_allowance_20261203/run_independent.py`.

**9tests PASS,0failure/error/skip,53.215seconds;0provider/networkcalls.** `independent-receipt.json` records8production source hashes unchanged during the run, test-script hash and8protected-file SHA/size checks unchanged. `independent.log` contains exact test output.

Verified fresh effective embedding46requests/522720inputtokens and reranker24requests/149684224reservedtokens; controller and per-request settings unchanged.46fake-transport admissions succeed,47whole-burst attempts fail before admission; embedding token cap522720passes/522721fails. Reranker oldcap+1 and newcap pass; newcap+1 fails before admission. Actual worker prepare with real Engine/tokenizer/cache manager receives exact limits and emits0provider preflight.

Closed spec rejects inflated/decreased values and float numeric aliases in budgets/profile. The float46.0 acceptance found during review was fixed and independently retested. Package plan uses effective46caps while sealed base remains23. Plan derivation uses its own frozen launch allowance despite a simulated future default change. Actual old sealed profile-v1 package inspection remains byte-preserving/23caps and rejects current-worktree execution. SAMErun/GRANT_KEY preserved; preexisting old grant blocks the newprofile. Newrequest filenamev2 does not create a new oncefence.

No confirmed P1/P2 remains in this tested allowance scope. Deterministic transport fixtures establish lifecycle/quota boundaries, not model quality. Actual worker prepare uses the frozen local lexical-plan loader; Main owns the full snapshot gate and real prepared package. No remote collect/deploy/inference performed.
