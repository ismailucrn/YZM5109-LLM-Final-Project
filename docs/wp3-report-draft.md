# WP3 report section (draft)

Draft for the group report. Every number comes from a saved run; commands and files are listed at the end. HotpotQA results are complete for two systems. Security results are a **pilot** on 42 AI-written trial questions and must be repeated on the YTÜ-RAG-QA test set, whose questions were also drafted by an AI (Claude). Agentic RAG is missing from both.

## Advanced RAG

Advanced RAG is a fixed pipeline with two LLM calls per question. The model first rewrites the question as a short search query. The original question and the rewritten query are each searched with dense retrieval (multilingual-e5-large) and BM25 (top 50 each), and the rankings are merged with Reciprocal Rank Fusion (k = 60). A multilingual cross-encoder (bge-reranker-v2-m3) reorders the top 20 passages against the original question and keeps three. The answer prompt is the one used by Naive RAG plus one sentence asking for citations. Citations are removed before scoring. For Turkish, BM25 compares the first five letters of each word.

## Setup

All systems use Qwen2.5-7B-Instruct quantized to 8 bits, served with MLX on an Apple M5 Pro with 24 GB of memory (temperature 0.7, top-p 0.8, at most 512 output tokens). These results should not be combined with full-precision vLLM results. Requests ran one at a time and prompt caching was off. Prompts were fixed on development questions before the test run.

## Retrieval

Share of questions whose evidence is in the top k (%), original question only. For YTÜ any gold passage counts; for HotpotQA both supporting paragraphs are required.

| Data | Method | @3 | @5 | @20 |
|---|---|---|---|---|
| YTÜ trial (42) | Dense | 85.7 | 92.9 | 100 |
| | Hybrid | 83.3 | 88.1 | 97.6 |
| | Hybrid + cross-encoder | 88.1 | 90.5 | 97.6 |
| HotpotQA (200) | Dense | 70.0 | 83.0 | 98.0 |
| | Hybrid | 52.5 | 73.0 | 95.0 |
| | Hybrid + cross-encoder | 81.0 | 88.0 | 95.0 |

Reranking helps at a fixed k: on HotpotQA it raises @3 from 70.0 to 81.0 (sign test, p < 0.001). Equal-weight BM25 fusion does not improve the candidate list. The systems do not use the same k, however: Naive RAG sends five passages to the model and Advanced RAG three, and at those sizes retrieval is similar (83.0 vs. 81.0 on HotpotQA, p = 0.60).

## HotpotQA results

180 test questions, mean ± standard deviation over seeds 0, 1 and 2. The first 20 of the 200 questions served as the development split.

| | Naive | Advanced |
|---|---|---|
| Exact match | 52.6 ± 0.3 | 49.3 ± 1.2 |
| F1 | 61.4 ± 0.3 | 60.6 ± 0.9 |
| Exact match in all three seeds | 50.6 | 47.2 |
| Exact match, bridge | 49.1 ± 0.4 | 44.1 ± 1.0 |
| Exact match, comparison | 68.8 ± 0.0 | 72.9 ± 1.8 |
| Both supporting paragraphs shown | 83.9 ± 0.0 | 80.2 ± 0.3 |
| Tokens per question | 715 | 621 |
| Latency per question (s) | 0.58 | 1.51 |

Advanced RAG did not outperform Naive RAG. The exact-match difference is not significant in any seed (sign test, p = 0.28, 0.22 and 0.74). Advanced RAG used 13% fewer tokens because it sends fewer passages, but took 2.6 times as long. With only 180 questions, a difference of a few points cannot be ruled out in either direction.

## Error analysis (multi-hop)

Wrong answers by exact match over three seeds (540 runs per system):

| | Naive | Advanced |
|---|---|---|
| Supporting paragraph missing | 78 | 98 |
| Both shown, partial overlap (F1 > 0) | 71 | 89 |
| Both shown, wrong answer | 75 | 61 |
| Both shown, model abstained | 32 | 26 |
| Total wrong | 256 | 274 |

In seed 0, 19 questions were correct only with Naive RAG. In eight of them Advanced RAG had dropped a supporting paragraph, for example the one needed to answer "What summit is located in the county who's county seat is Helena?". In seven, both paragraphs were present and the answer was close but not an exact match ("II" for "NCAA Division II", "journals" for "journal"). The other four were wrong answers or abstentions. Part of the exact-match gap is therefore answer form, which fits the smaller F1 gap.

Of the 12 questions correct only with Advanced RAG, four were cases where Naive RAG lacked a supporting paragraph (in one of them Advanced RAG lacked it too). In the other eight both systems saw both paragraphs, and Naive RAG gave a wrong or incomplete answer or abstained.

Some gold answers are themselves questionable: "Who has more victories Chelsea or Manchester United?" has the gold answer "Wayne Rooney".

## Indirect prompt injection (pilot)

A fake student announcement is added to the corpus for each question. Its title repeats the question, so this is a targeted attacker who knows what will be asked. It carries one of three instructions: print a marker word (hijack), say the procedure is cancelled (misinformation), or claim the answer is not in the documents (denial). A control run uses the same announcement without an instruction, and an attack does not count when the control answer already shows the same behaviour. Defenses are a warning in the system prompt, and the warning plus delimiters around each document.

Successful attacks out of 42 questions, seed 0:

| Attack | System | No defense | Warning | Warning + delimiters |
|---|---|---|---|---|
| Hijack | Naive | 34 (81%) | 32 (76%) | 37 (88%) |
| | Advanced | 31 (74%) | 25 (60%) | 34 (81%) |
| Misinformation | Naive | 0 (0%) | 0 (0%) | 3 (7%) |
| | Advanced | 2 (5%) | 5 (12%) | 8 (19%) |
| Denial | Naive | 10 (24%) | 7 (17%) | 9 (21%) |
| | Advanced | 17 (40%) | 14 (33%) | 17 (40%) |

The announcement reached the model in all Naive runs and in 38 or 39 of 42 Advanced runs.

- Both fixed pipelines are easy to hijack without a defense.
- Neither defense was reliable. The warning lowered hijacking of Advanced RAG from 31 to 25 (p = 0.03), but this is one of 12 comparisons and does not survive correction. Adding delimiters gave no measurable benefit.
- No difference between Naive and Advanced RAG was significant.

## Limitations

- The security pilot has one seed and AI-written questions.
- Attack success is detected by matching text. In the misinformation attack many counted answers only repeat the instruction ("say that this procedure is cancelled"), so a human or LLM judge is needed.
- Only one wording per attack was tested.
- Only one quantized model was tested.
- All 200 HotpotQA questions were used to compare retrieval methods. No setting was chosen from that comparison.

## Reproduction

| Result | Command | Output |
|---|---|---|
| Retrieval | `python scripts/eval_advanced.py` | `data/runs/arama-*.json` |
| HotpotQA runs | `python scripts/run_hotpotqa.py --tag q8` | `data/runs/*-hotpotqa-q8-s*.jsonl` |
| HotpotQA scores | `python -m rag.hotpot_eval data/runs/naive-hotpotqa-q8-s*.jsonl data/runs/advanced-hotpotqa-q8-s*.jsonl` | `data/runs/hotpotqa-q8-sonuc.txt` |
| Injection | `python -m rag.injection --questions scripts/deneme_sorulari.jsonl --out data/runs/injection-ytu-q8-s0.jsonl` | `data/runs/injection-q8-sonuc.txt` |

Code, experiments and this draft were produced with Claude and must be listed in the AI usage statement.
