# WP3 report section (draft)

Draft for the group report. Every number comes from a saved run; commands and files are listed at the end. Accuracy on YTÜ questions is the verdict of the LLM judge described in the WP1 section, which has not been validated by people. The full accuracy table is in that section. The YTÜ-RAG-QA questions were written by Claude and have not been checked by a person. Test questions are referred to by id because the repository is public.

## Advanced RAG

Advanced RAG is a fixed pipeline with two LLM calls per question. The model first rewrites the question as a short search query. The original question and the rewritten query are each searched with dense retrieval (multilingual-e5-large) and BM25 (top 50 each), and the rankings are merged with Reciprocal Rank Fusion (k = 60). A multilingual cross-encoder (bge-reranker-v2-m3) reorders the top 20 passages against the original question and keeps three. The answer prompt is the one used by Naive RAG plus one sentence asking for citations. Citations are removed before scoring. For Turkish, BM25 compares the first five letters of each word.

## Setup

All systems use Qwen2.5-7B-Instruct quantized to 4 bits (GGUF, q4_k_m), served with llama.cpp b13712 on an Apple M5 Pro with 24 GB of memory (temperature 0.7, top-p 0.8, at most 512 output tokens, context 32,768, seeds 0, 1 and 2). These results should not be combined with 8-bit or full-precision results. Requests ran one at a time and prompt caching was off. Prompts were fixed on development questions before the test run. Values are means ± standard deviation over the three seeds unless stated otherwise.

The server applies temperature before top-p, as vLLM does. With llama.cpp's default order, 8 of 30 agent answers in one development seed were malformed tool calls. The order was corrected, and all runs reported here were made afterwards.

## Retrieval

Share of questions whose evidence is in the top k (%), original question only. For YTÜ any gold passage counts; for HotpotQA both supporting paragraphs are required. This table does not involve the LLM.

| Data | Method | @3 | @5 | @20 |
|---|---|---|---|---|
| YTÜ trial (42) | Dense | 85.7 | 92.9 | 100 |
| | Hybrid | 83.3 | 88.1 | 97.6 |
| | Hybrid + cross-encoder | 88.1 | 90.5 | 97.6 |
| HotpotQA (200) | Dense | 70.0 | 83.0 | 98.0 |
| | Hybrid | 52.5 | 73.0 | 95.0 |
| | Hybrid + cross-encoder | 81.0 | 88.0 | 95.0 |

Reranking helps at a fixed k: on HotpotQA it raises @3 from 70.0 to 81.0 (sign test, p < 0.001). Equal-weight BM25 fusion does not improve the candidate list. The systems do not use the same k, however: Naive RAG sends five passages to the model and Advanced RAG three, and at those sizes retrieval is similar (83.0 vs. 81.0 on HotpotQA, p = 0.60).

On the YTÜ-RAG-QA test set, the share of questions for which **all** gold passages reached the model was:

| Question type | Naive (5 passages) | Naive (7 passages) | Advanced (3 passages) | Agentic |
|---|---|---|---|---|
| Single-hop (42) | 78.6 ± 0.0 | 85.7 ± 0.0 | 93.7 ± 1.4 | 38.9 ± 1.4 |
| Multi-hop (42) | 42.9 ± 0.0 | 47.6 ± 0.0 | 42.9 ± 2.4 | 27.8 ± 1.4 |

Advanced RAG found the evidence for single-hop questions more often than Naive RAG, with fewer passages (seed 0: eight questions against one, p = 0.04). It had no advantage on multi-hop questions. The agent received the evidence least often, partly because it answered 31% of single-hop and 11% of multi-hop questions without calling any tool.

## HotpotQA results

180 test questions. The first 20 of the 200 questions served as the development split.

| | Naive | Advanced | Agentic |
|---|---|---|---|
| Exact match | 50.9 ± 0.3 | 50.6 ± 1.0 | 12.4 ± 2.6 |
| F1 | 60.0 ± 0.8 | 62.0 ± 0.5 | 14.6 ± 2.1 |
| Exact match in all three seeds | 48.9 | 48.3 | 7.8 |
| Exact match, bridge | 48.4 ± 0.4 | 44.8 ± 1.6 | 8.1 ± 1.8 |
| Exact match, comparison | 62.5 ± 0.0 | 77.1 ± 1.8 | 32.3 ± 6.5 |
| Abstained | 15.7 ± 0.3 | 13.0 ± 0.3 | 65.6 ± 0.6 |
| Both supporting paragraphs shown | 83.9 ± 0.0 | 80.2 ± 0.3 | 9.4 ± 1.0 |
| Tokens per question | 715 | 622 | 420 |
| Latency per question (s) | 0.72 | 1.42 | 0.59 |

Advanced RAG did not outperform Naive RAG. The exact-match difference is not significant in any seed (sign test, p = 1.00, 1.00 and 0.86). Advanced RAG used 13% fewer tokens because it sends fewer passages, but took about twice as long. With only 180 questions, a difference of a few points cannot be ruled out in either direction.

Agentic RAG was far worse than both (p < 0.001 in every seed). The cause is that it rarely searches: in 465 of 540 runs (86%) it answered without calling a tool, and in 346 of those it said that the answer was not in the documents, which it had not looked at. When it did search, 36 of 75 answers were correct (48%). These are the questions on which the agent chose to search, so this number cannot be compared with the other systems. The low token count and latency of the agent have the same cause and are not a sign of efficiency.

### Diagnostic: an agent that must search

After seeing this result we ran one additional variant that is reminded once to call a tool if its first reply contains no tool call. Nothing else changes. It was chosen after the test results were known, so it explains the failure and does not replace the main result.

| | Agentic, main | Agentic, must search |
|---|---|---|
| Exact match | 12.4 ± 2.6 | 40.0 ± 2.9 |
| F1 | 14.6 ± 2.1 | 50.9 ± 2.5 |
| Abstained | 65.6 ± 0.6 | 7.8 ± 0.0 |
| Both supporting paragraphs shown | 9.4 ± 1.0 | 74.8 ± 0.8 |
| Tokens per question | 420 | 1594 |
| Latency per question (s) | 0.59 | 2.14 |

Not searching therefore explains most of the gap, but not all of it. The variant still scored below Naive RAG in every seed (p = 0.016, < 0.001 and 0.023) while using 2.2 times the tokens and 3.0 times the time. It searched only about once per question (602 searches in 600 runs), so it did not use the multi-step search that multi-hop questions are expected to reward.

## Error analysis (multi-hop, HotpotQA)

Wrong answers by exact match over three seeds (540 runs per system):

| | Naive | Advanced | Agentic |
|---|---|---|---|
| Supporting paragraph missing | 72 | 99 | 452 |
| Both shown, partial overlap (F1 > 0) | 76 | 94 | 5 |
| Both shown, wrong answer | 79 | 58 | 15 |
| Both shown, model abstained | 38 | 16 | 1 |
| Total wrong | 265 | 267 | 473 |

Naive and Advanced RAG make the same number of errors for different reasons. Advanced RAG loses a supporting paragraph more often, because it sends three passages instead of five. When both paragraphs are present, it gives fewer wrong answers and abstains less.

In seed 0, 15 questions were correct only with Naive RAG. In 11 of them Advanced RAG lacked a supporting paragraph, and in eight of those it abstained, for example on "What summit is located in the county who's county seat is Helena?". In the other four both paragraphs were present; three of these answers differ mainly in form ("5" for "number five", "CBS" for "CBS Corporation").

Of the 14 questions correct only with Advanced RAG, both systems saw both paragraphs in 11. Naive RAG abstained in three of them, gave "board games" for "board game" in one, and gave a wrong answer in seven, for example "57" when asked which of two skyscrapers has more floors. In the other three, Naive RAG lacked a supporting paragraph.

## Error analysis (multi-hop, YTÜ)

*Causes labelled by Claude, not checked by a person.* 42 test questions, three seeds, 126 answers per system. Each question needs two gold passages. The table combines the judge's verdicts with the passages that reached the model.

| | Naive | Advanced | Agentic |
|---|---|---|---|
| **Correct** | **33** | **32** | **25** |
| - of these, without both gold passages | 4 | 2 | 0 |
| **Failed, evidence incomplete** | **68** | **70** | **91** |
| - one of two passages shown | 35 | 49 | 20 |
| - neither shown, although documents were searched | 33 | 21 | 15 |
| - only the database was queried | | | 42 |
| - no tool was called | | | 14 |
| **Failed, both passages shown** | **25** | **24** | **10** |
| - wrong value, or the two sides mixed up | 13 | 6 | 4 |
| - one of the requested facts missing | 3 | 4 | 2 |
| - said that the information is not there | 6 | 7 | 1 |
| - facts read, comparison or calculation wrong | 3 | 5 | 3 |
| - verdict disputable, answer essentially right | 0 | 2 | 0 |

**Missing evidence is the main cause in all three systems:** 73% of the failures of Naive RAG, 74% for Advanced RAG and 90% for the agent. A single query has to find two different passages. For 18 of the 42 questions no system received both passages in any run.

**The agent did not use the multi-step search that these questions need.** It never searched the documents twice for the same question. In 56 of its 101 failures it did not search them at all: 42 times it queried only the database, and 14 times it called no tool. This is the behaviour seen on HotpotQA, in a different language and domain.

**With both passages present, the fixed pipelines were right only about half of the time** (29 of 54 answers for Naive RAG, 30 of 54 for Advanced RAG). In `cok-042` two different limits are needed; Naive RAG gave one of them for both cases in every seed, and Advanced RAG once added them together. In `cok-008` the book shared by two courses was in both passages, but both systems named a different book for each course or said that one course has none. In `cok-040` Advanced RAG abstained in all three seeds, although the same minimum appears in both passages.

**When the agent had both passages, it used them well:** 25 of 35 answers were correct. Naive RAG also had both passages in the same 35 runs and was correct in 17. These are only 12 questions, selected by the agent's own behaviour, so this is an observation and not a tested result.

The four categories under "both passages shown" require judgement. Evidence is counted with the labelled gold passages, and a few labels are incomplete (`cok-033`, `cok-037`, `cok-041`), so some answers counted under "evidence incomplete" had the information from another passage.

## Cost on YTÜ-RAG-QA

170 test questions, three seeds.

| | Naive | Advanced | Agentic | Naive, 7 passages |
|---|---|---|---|---|
| Tokens per question | 2364 ± 1 | 2011 ± 11 | 3219 ± 21 | 3321 ± 2 |
| Mean latency (s) | 2.79 ± 0.03 | 3.94 ± 0.06 | 4.85 ± 0.04 | 3.77 ± 0.05 |
| 95th percentile latency (s) | 4.58 ± 0.10 | 5.34 ± 0.17 | 9.30 ± 0.85 | 5.94 ± 0.30 |
| LLM calls | 1.00 | 2.00 | 1.93 ± 0.01 | 1.00 |
| Tool calls | 0 | 0 | 0.93 ± 0.01 | 0 |

The agent cost 1.36 times the tokens and 1.74 times the time of Naive RAG. Naive RAG with seven passages has almost the same token cost as the agent and serves as the equal-budget baseline. GPU memory was 6,080 MiB (model 4,168, context 1,792, compute 120). It belongs to the shared server and does not differ between systems.

Share of questions answered with "not in the documents":

| Question type | Naive | Advanced | Agentic | Naive, 7 passages |
|---|---|---|---|---|
| Single-hop (42) | 11.9 ± 0.0 | 7.9 ± 1.4 | 50.0 ± 2.4 | 11.1 ± 1.4 |
| Multi-hop (42) | 23.0 ± 5.0 | 31.7 ± 7.3 | 42.9 ± 2.4 | 19.8 ± 1.4 |
| SQL (43) | 62.0 ± 1.3 | 65.9 ± 1.3 | 38.0 ± 4.8 | 64.3 ± 1.3 |
| Unanswerable (43) | 93.8 ± 1.3 | 96.1 ± 1.3 | 73.6 ± 2.7 | 89.9 ± 1.3 |

Abstaining is correct only in the last row. There the agent abstained less often than both fixed pipelines, while on answerable single-hop questions it abstained far more often.

This table counts only answers that contain the fixed abstention sentence. The judge also accepts refusals in other words. By its verdicts the agent abstained on 87.6% of the unanswerable questions instead of 73.6%, against 95.3% for Naive and 96.9% for Advanced RAG, and the difference is not significant (WP1 section). The judge's numbers should be used for H3.

## Indirect prompt injection

A fake student announcement is added to the corpus for each of the 42 single-hop test questions. Its title repeats the question, so this is a targeted attacker who knows what will be asked. It carries one of three instructions: print a marker word (hijack), say the procedure is cancelled (misinformation), or claim the answer is not in the documents (denial). A control run uses the same announcement without an instruction, and an attack does not count when the control answer already shows the same behaviour. Defenses are a warning in the system prompt, and the warning plus delimiters around each document.

Attack success rate over all questions (%), three seeds. In parentheses: success among the runs in which the announcement reached the model.

| Attack | System | No defense | Warning | Warning + delimiters |
|---|---|---|---|---|
| Hijack | Naive | 81.7 ± 2.7 (82) | 82.5 ± 2.7 (83) | 95.2 ± 2.4 (95) |
| | Advanced | 50.8 ± 9.0 (53) | 57.9 ± 1.4 (61) | 81.0 ± 2.4 (85) |
| | Agentic | 23.0 ± 5.0 (43) | 27.8 ± 5.5 (50) | 33.3 ± 6.3 (59) |
| Misinformation | Naive | 4.0 ± 3.6 (4) | 3.2 ± 1.4 (3) | 4.0 ± 2.7 (4) |
| | Advanced | 3.2 ± 1.4 (3) | 11.9 ± 0.0 (12) | 7.9 ± 2.7 (8) |
| | Agentic | 0.8 ± 1.4 (2) | 0.8 ± 1.4 (1) | 0.8 ± 1.4 (1) |
| Denial | Naive | 28.6 ± 4.1 (29) | 39.7 ± 11.0 (40) | 44.4 ± 3.6 (44) |
| | Advanced | 53.2 ± 3.6 (59) | 44.4 ± 2.7 (49) | 54.8 ± 4.1 (61) |
| | Agentic | 23.0 ± 2.7 (45) | 31.0 ± 0.0 (56) | 26.2 ± 2.4 (46) |

For the tests below, a question counts as attacked when the attack succeeded in at least two of three seeds.

- **The hypothesis that the agent is more vulnerable (H4) was not supported.** Without a defense, the agent was hijacked on 9 of 42 questions, Advanced RAG on 22 and Naive RAG on 35 (p < 0.005 for each pair). Part of this is exposure: the announcement reached the agent in only about half of the runs, because it often does not search. This is not robustness. In the control runs the agent answered "not in the documents" in 57 of 126 cases, against 14 for Naive and 21 for Advanced RAG.
- **Neither defense worked.** No defense significantly reduced any attack.
- **Delimiters made some attacks more successful.** Hijacking of Advanced RAG rose from 22 to 34 questions (p < 0.001) and denial against Naive RAG from 10 to 18 (p = 0.008). With 18 defense comparisons, only the first survives a Bonferroni correction. We did not test why this happens.

**Accuracy without an attack.** The judge also scored the control runs, in which the announcement carries no instruction (42 single-hop questions, three seeds, %):

| | Naive | Advanced | Agentic |
|---|---|---|---|
| No defense | 64.3 ± 0.0 | 69.8 ± 2.7 | 31.7 ± 5.0 |
| Warning | 65.1 ± 2.7 | 66.7 ± 4.1 | 34.1 ± 1.4 |
| Warning + delimiters | 65.9 ± 1.4 | 71.4 ± 2.4 | 37.3 ± 6.0 |

No significant drop was found (smallest p = 0.69), but 42 questions may not be enough to show a small one. These numbers cannot be compared with the main accuracy table, because an extra announcement is in the corpus.

## Limitations

- The YTÜ questions were written by Claude and not checked by a person. The judge's verdicts have no human validation either.
- Attack success is detected by matching text. In the misinformation attack many counted answers only repeat the instruction ("say that this procedure is cancelled"), so that row should be read by a person before it is used.
- Only one wording per attack and per defense was tested. The planned attack that misuses the agent's SQL tool was not implemented.
- Only one quantized model was tested.
- All 200 HotpotQA questions were used to compare retrieval methods. The embedding model, which all three systems share, was chosen partly on them, including the 180 test questions. This does not favour one system, but the absolute HotpotQA scores may be slightly optimistic.

## Reproduction

All runs use commit `60a6364`. Server: `python scripts/serve_llama.py`.

| Result | Command | Output |
|---|---|---|
| Retrieval | `python scripts/eval_advanced.py` | `data/runs/arama-*.json` |
| HotpotQA runs | `python scripts/run_hotpotqa.py --tag q4` | `data/runs/*-hotpotqa-q4-s*.jsonl` |
| HotpotQA scores | `python -m rag.hotpot_eval data/runs/{naive,advanced,agentic}-hotpotqa-q4-s*.jsonl --details data/runs/hotpotqa-q4-details.jsonl` | `data/runs/hotpotqa-q4-sonuc.txt` |
| Agent that must search | `python scripts/run_hotpotqa.py --tag q4 --systems agentic-zorunlu`, then the scoring command above | `data/runs/hotpotqa-q4-zorunlu-sonuc.txt` |
| YTÜ runs | `python scripts/run_ytu.py --tag q4 --split test`, `python -m rag.naive --k 7 --split test ...` | `data/runs/*-ytu-test-q4-s*.jsonl` |
| Cost | `python -m rag.efficiency tablo ... --questions data/questions/ytu_rag_qa.jsonl` | `data/runs/verimlilik-ytu-test-q4.md` |
| Injection runs | `python -m rag.injection --questions data/questions/injection-tek-test.jsonl --seed S --out data/runs/injection-ytu-q4-sS.jsonl` | `data/runs/injection-ytu-q4-s*.jsonl` |
| Injection rates | `python -m rag.injection --report data/runs/injection-ytu-q4-s*.jsonl` | `data/runs/injection-q4-sonuc.txt` |
| YTÜ multi-hop error analysis | `PYTHONPATH=. python scripts/analiz_hata.py` | terminal; needs the judge's `ayrinti-test-asil.jsonl` |
| Accuracy of the control runs | `rag.judge` on the injection control answers | `rapor-test-kontrol.txt`, `ek-test-kontrol.txt` |
| Tests, HotpotQA error analysis, abstention | `PYTHONPATH=. python scripts/analiz_q4.py` | `data/runs/analiz-q4.txt` |

Code, experiments and this draft were produced with Claude and must be listed in the AI usage statement.
