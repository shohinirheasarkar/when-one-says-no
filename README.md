# When one says no

Research portfolio of Shohini Rhea Sarkar, on AI safety and interpretability: https://shohinirheasarkar.github.io/when-one-says-no/

When one AI agent in a group refuses, what makes the others listen? The page tells that story and reports a small pilot.

| Where | What |
| --- | --- |
| `docs/` | The published page |
| `pilot/dilemmas.py` | 24 dilemmas, each setting a larger benefit against one norm |
| `pilot/run.py` | The pilot: group discussion, lone dissent, argument labels, component swaps, layer patching |
| `pilot/analyze.py` | Turns raw outputs into the numbers on the page |
| `pilot/loci2.py`, `analyze_loci2.py` | A small running agent (memory search, tool, router, teammate) with planted causes, plus a control for the dissent result |
| `pilot/loci3.py`, `analyze_loci3.py` | Follow-up with its prediction written first: the same questions answered quickly and with reasoning, and short empty "reasons" |
| `results/` | Raw outputs for each run |

These tests use small open models on CPU. The first two are exploratory. `loci3.py` states its main prediction in the file, which was committed before the run. They are side tests for this page, not results of the Causal Loci project.
