# Demo pass / fail PR examples

Open these against **EvalGate-CI** while the checker still gates the bundled demo.
They change **answer-step code**, not an environment degrade flag.

## Failing PR (`examples/demo-fail-weak-answer`)

Replace `evalgate_demo/generator.py` `generate()` so answers ignore retrieved context
and return a generic handbook line (same failure mode as the weak-prompt example).

Expected: GitHub Action **FAIL** + bot comment with flipped cases.

## Passing PR (`examples/demo-pass-answer-tweak`)

Harmless answer-step tweak: keep extractive behavior, bump `prompt_version` /
prefer slightly fewer sentences. Expected: GitHub Action **PASS** + bot comment.

## How to open (after `gh auth login`)

From a clean `main` (or commit current work first):

```bat
git fetch origin
git checkout main
git pull

git checkout -b examples/demo-fail-weak-answer
copy /Y examples\demo-prs\generator_fail.py evalgate_demo\generator.py
git add evalgate_demo\generator.py
git commit -m "examples: weaken demo answer step to fail the golden gate"
git push -u origin HEAD
gh pr create --title "example: failing EvalGate comment (weak answer step)" --body "Demonstrates a FAIL gate + PR bot comment from an answer-step code change."

git checkout main
git checkout -b examples/demo-pass-answer-tweak
copy /Y examples\demo-prs\generator_pass.py evalgate_demo\generator.py
git add evalgate_demo\generator.py
git commit -m "examples: harmless answer-step tweak that should still pass"
git push -u origin HEAD
gh pr create --title "example: passing EvalGate comment (answer-step tweak)" --body "Demonstrates a PASS gate + PR bot comment from a small answer-step code change."
```

Keep both PRs open as public portfolio examples. Repeat the same pattern later on `python-docs-rag`.
