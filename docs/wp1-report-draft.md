# WP1 report section (draft)

Draft for the group report. Every number comes from a saved run or measurement; commands and files are listed at the end. Preliminary development trials made with an earlier server setting are not reported here. Test questions are referred to by id because the repository is public.

## YTÜ documents and indexing

The corpus consists of public Yıldız Technical University documents, downloaded on 22 December 2026: regulations and directives, the 2026-2027 academic calendars, the website of the Department of Artificial Intelligence and Data Engineering, and the course pages of the department in the Bologna information system. After cleaning there are 205 documents. Of these, 101 are searchable as text, 82 were moved to the SQL database, 15 were archived because they describe earlier terms, and 7 were removed, mostly pages that contain only links.

Two decisions affect the questions. Class and exam times are only in the database, because plain text search could otherwise answer the SQL questions. Of the 98 course pages, only the 29 with written content are searchable.

Searchable documents are split at article and heading boundaries into 799 passages (median 105 words, longest 372). Each passage starts with its document and section title, carries source, term and course-code metadata, and has a fixed identifier that the questions use as gold evidence. An automatic check of the data and database (28 rules, such as unique identifiers, continuous article numbers and matching dates and weekdays) passed. The text of five directives could not be verified word for word against the originals.

**Embedding model.** We compared the two candidates from the proposal. The table gives the share of questions whose evidence is in the top k (%). For YTÜ one gold passage is enough; for HotpotQA both supporting paragraphs are required.

| Data | Model | @1 | @3 | @5 | @10 | @20 |
|---|---|---|---|---|---|---|
| YTÜ trial (42) | multilingual-e5-large | 64.3 | 85.7 | 92.9 | 100 | 100 |
| | bge-m3 | 66.7 | 85.7 | 92.9 | 95.2 | 95.2 |
| HotpotQA (200) | multilingual-e5-large | 0 | 70.0 | 83.5 | 95.0 | 98.0 |
| | bge-m3 | 0 | 62.5 | 75.0 | 87.5 | 94.5 |

The models tie on YTÜ at k = 5, and multilingual-e5-large is better on HotpotQA (24 questions against 7, sign test, p = 0.003), so all three systems use it. These vectors were computed in bfloat16 on a CPU, which may explain the small difference from the 83.0 reported in the WP3 section. The model reads at most 512 tokens: 47 of the 799 passages are longer, and 2% of all tokens are therefore invisible to search. The language model still receives the full passage. Search is exact cosine similarity over all vectors.

**Contextual retrieval was added but kept off.** In this method, a one- or two-sentence description of where a passage belongs in its document is added to the text that is searched. We generated these descriptions with Claude Haiku and built a second index. On 58 trial and development questions there was no significant gain (Naive retrieval 81.0 to 89.7, p = 0.18; Advanced retrieval 81.0 to 79.3, p = 1.00), so the setting was fixed to off for all systems before the test questions were measured. We did not have the time or resources to repeat all experiments with it on. The test measurement below covers retrieval only and did not change the setting.

| Evidence in the passages sent to the model, 84 test questions (%) | Off | On | Gained / lost | p | 95% interval of the difference |
|---|---|---|---|---|---|
| Dense, top 5 (Naive) | 60.7 | 65.5 | 5 / 1 | 0.22 | 0.0 to +10.7 |
| Hybrid + cross-encoder, top 3 (Advanced, without query rewriting) | 70.2 | 76.2 | 7 / 2 | 0.18 | 0.0 to +13.1 |

No gain was shown, but a small gain cannot be ruled out. The effect on answers was not measured.

## The YTÜ-RAG-QA question set

The set has 200 Turkish questions, 50 of each type: single-hop, multi-hop, SQL and unanswerable. The development split has 30 questions (8, 8, 7, 7) and the test split 170 (42, 42, 43, 43). Every question has a gold answer. Single-hop and multi-hop questions also list their gold passages, SQL questions the query that produces the answer. Each test multi-hop question needs two passages, which come from different documents in 25 of 42 questions.

**The questions and gold answers were written by Claude, not by hand as the proposal planned.** Claude then checked them a second time: document answers against their passages, SQL answers against the original timetable and exam files, and unanswerable questions with a keyword search over all data. Two questions were corrected. The team also checked the 200 questions and their gold answers. A script verifies the format, the passage identifiers and that every SQL query runs.

After the test run, Claude checked all 200 gold answers once more and found no wrong one. In a few questions, however, the list of gold passages is incomplete. In three of them this affects the saved runs: a system retrieved an unlabelled passage that contains all (`tek-039`) or part (`cok-033`, `cok-041`) of the needed evidence. The question file was left unchanged because the final runs used it.

## Naive RAG

Naive RAG embeds the question, retrieves the five most similar passages and makes one LLM call. The prompt tells the model to use only the given documents, to answer briefly in Turkish, and to write a fixed sentence ("Bu bilgi belgelerde yok.") when the answer is not there. Advanced RAG uses the same prompt with one added sentence. Every run stores the retrieved passages, the messages, the answer, the token counts and the latency.

The proposal planned to serve Qwen2.5-7B-Instruct with vLLM. **We used a 4-bit version (GGUF, q4_k_m) with llama.cpp instead.** The hardware, server and sampling settings are the same for all systems and are given in the WP3 section. The results should not be read as results of the full-precision model.

## Measuring accuracy: the LLM judge

A judge model sees the question, the gold answer and the system's answer, and returns one of three verdicts: correct, wrong, or no answer. There is no partial credit: if a question asks for two things, both must be right. For unanswerable questions "no answer" is the correct verdict. The judge does not see which system wrote the answer, and identical answers to the same question are scored once. The fixed abstention sentence is counted as "no answer" without calling the judge.

The judge is Gemma 4 12B (Google's 4-bit QAT file, temperature 0), from a different model family than the system under test. Its instructions were written and revised only on development questions. The first two checks below were made before the test answers were scored, and the instructions did not change afterwards.

| Check | Agreement |
|---|---|
| Development answers of the final runs, compared with Claude's own reading | 128 of 130 |
| Synthetic answers written by Claude with a known verdict | 45 of 48 |
| 50 test answers (42 questions), compared with labels given by Claude without seeing the judge's verdicts and later checked by a team member | 48 of 50, Cohen's kappa 0.92 |

**Claude labelled the 50 test answers first. A team member then went through the same answers and reached the same result on each of them.** This check was made after Claude's labels, so it is not a separate set of human labels, and the kappa value describes the judge and Claude's labels. Claude also wrote the questions, the gold answers and the judge's instructions, so shared mistakes are possible. In both disagreements on test answers the judge was the stricter one.

**Faithfulness** is measured separately. The judge splits an answer into claims and must quote a passage for each one, without seeing the gold answer. Code checks that the quotes occur in the documents. An answer is unfaithful if any claim is unsupported.

## Accuracy on YTÜ-RAG-QA

170 test questions, three seeds, mean ± standard deviation (%).

| Question type | Naive | Advanced | Agentic | Naive, 7 passages |
|---|---|---|---|---|
| Single-hop (42) | 70.6 ± 3.6 | 77.0 ± 2.7 | 32.5 ± 1.4 | 70.6 ± 1.4 |
| Multi-hop (42) | 26.2 ± 4.1 | 25.4 ± 2.7 | 19.8 ± 3.6 | 27.0 ± 1.4 |
| SQL (43) | 2.3 ± 0.0 | 2.3 ± 0.0 | 24.0 ± 1.3 | 1.6 ± 1.3 |
| Unanswerable (43) | 95.3 ± 0.0 | 96.9 ± 1.3 | 87.6 ± 1.3 | 93.0 ± 0.0 |
| All (170) | 48.6 ± 1.5 | 50.4 ± 0.3 | 41.2 ± 0.6 | 48.0 ± 0.3 |
| All without SQL (127) | 64.3 ± 2.0 | 66.7 ± 0.5 | 47.0 ± 0.5 | 63.8 ± 0.8 |
| Correct in all three seeds (pass³) | 45.3 | 47.1 | 32.4 | 45.9 |
| Abstained on answerable questions (127) | 33.1 ± 0.8 | 34.1 ± 1.2 | 47.8 ± 2.0 | 31.5 ± 0.8 |
| Unfaithful answers, share of all questions | 22.7 ± 0.7 | 22.5 ± 0.7 | 20.2 ± 3.2 | not measured |

The row without SQL is needed because only the agent has the SQL tool. An advantage on SQL questions shows the value of the tool, not of the agent's control flow.

The tests below are two-sided sign tests over questions. A question counts as correct for a system when at least two of its three seeds are correct. Cells show the questions that only the first or only the second system got right. With 15 tests, a Bonferroni correction requires p < 0.0033; the SQL differences do not pass it.

| Question type | Naive / Advanced | Naive / Agentic | Advanced / Agentic |
|---|---|---|---|
| Single-hop | 3 / 6, p = 0.51 | 17 / 0, p < 0.001 | 23 / 3, p < 0.001 |
| Multi-hop | 3 / 2, p = 1.00 | 4 / 2, p = 0.69 | 6 / 5, p = 1.00 |
| SQL | 0 / 0, p = 1.00 | 1 / 11, p = 0.006 | 1 / 11, p = 0.006 |
| Unanswerable | 0 / 1, p = 1.00 | 4 / 1, p = 0.38 | 5 / 1, p = 0.22 |
| All without SQL | 6 / 9, p = 0.61 | 25 / 3, p < 0.001 | 34 / 9, p < 0.001 |

Over all 170 questions, SQL included, the agent is behind both systems but the difference is not significant (p = 0.08 against Naive and 0.06 against Advanced RAG).

- **H1 is supported, and the result is stronger than expected.** On single-hop questions Advanced RAG did not only match the agent but clearly beat it, with 39% fewer tokens (1,892 against 3,101 per question). Naive RAG beat it as well.
- **H2 is supported only for SQL questions.** The agent answered 24.0% of them, against 2.3% for the systems without database access, and only 9.3% in all three seeds. On multi-hop questions no system was shown to be better, and the agent had the lowest average.
- **H3 is not confirmed.** The agent did abstain less often on unanswerable questions (87.6% against 95.3% and 96.9%), but the difference is not significant.
- **Naive and Advanced RAG could not be separated** on any question type.
- **Giving Naive RAG the agent's token budget changed nothing measurable.** With seven passages it uses 3,321 tokens per question, about as many as the agent (3,219), and is as accurate as with five (p = 0.73). At this equal budget it beats the agent when SQL is excluded (27 questions against 7, p < 0.001). Over all questions the difference is not significant (p = 0.18).

For this model and these questions, the agent's extra cost (1.36 times the tokens and 1.74 times the latency of Naive RAG, see the WP3 section) bought accuracy only where the SQL tool was needed.

Claude also read the answers that the judge marked as wrong. It found two clear mistakes (`sql-014`, Agentic, seed 0; `cok-043`, Advanced, seed 0) and four debatable verdicts. Counting all six as correct would give 50.8% for Advanced and 42.0% for Agentic RAG overall and leave Naive RAG at 48.6%, so no conclusion changes. The table keeps the judge's verdicts. Answers marked as correct were not re-read in the same way.

## Faithfulness

The same judge model checked whether each answer follows from the material shown to the system, for all three seeds. For the agent this includes SQL results. Counts are out of 510 runs per system.

| | Naive | Advanced | Agentic |
|---|---|---|---|
| Gave an answer | 261 | 255 | 212 |
| Faithful, share of given answers (%) | 55.6 ± 1.4 | 54.9 ± 0.9 | 51.5 ± 6.3 |
| - single-hop | 93 of 111 | 93 of 116 | 34 of 61 |
| - multi-hop | 46 of 98 | 37 of 93 | 24 of 64 |
| - SQL | 5 of 46 | 10 of 42 | 46 of 71 |
| - unanswerable | 1 of 6 | 0 of 4 | 5 of 16 |
| Correct and faithful | 117 | 114 | 78 |
| Correct but unfaithful | 8 | 18 | 19 |
| Wrong but faithful | 28 | 26 | 31 |
| Wrong and unfaithful | 108 | 97 | 84 |

About half of the given answers contain at least one claim that the shown material does not support. The share of unfaithful answers over all questions does not differ significantly between any two systems in any seed (smallest p = 0.13). Faithfulness and accuracy measure different things: an answer can repeat a passage correctly and still answer another question.

These numbers have not been checked by a person. The judge is also weak at noticing that an SQL query measured the wrong thing: it accepted five invented agent answers (`cevaplanamaz-007` and `cevaplanamaz-040`, see below) as faithful. For 19 answers counted as faithful, at least one quote was not found word for word in the documents.

## Error analysis: single-hop questions

The table combines the judge's verdicts with whether the gold passage reached the model (126 runs per system: 42 questions, three seeds).

| | Naive | Advanced | Agentic |
|---|---|---|---|
| Evidence shown, correct | 86 | 94 | 40 |
| Evidence shown, wrong | 13 | 19 | 7 |
| Evidence shown, abstained | 0 | 5 | 2 |
| Evidence missing, abstained | 15 | 5 | 63 |
| Evidence missing, wrong | 9 | 0 | 13 |
| Evidence missing, correct | 3 | 3 | 1 |

**The agent's main problem is not searching.** In 39 of its 63 abstentions without evidence it had called no tool at all, and in 11 more it had queried only the database. When the evidence did reach it, 40 of 49 answers were correct (82%), close to Naive RAG's 86 of 99 (87%).

**Advanced RAG finds more evidence but uses it less well.** It showed the gold passage in 118 of 126 runs against 99 for Naive RAG, but 24 of those 118 runs still failed. This is why its better retrieval turned into only a small, non-significant gain.

The rest of this part describes Naive RAG's 37 failed runs.

**When retrieval worked, the model always answered, and 13 of 99 answers were wrong.** The gold passage was among the five for 33 of 42 questions. The 13 wrong answers come from seven questions:

- *Similar rules are mixed up.* In `tek-031`, about a deadline for graduate students, the passages contained both the graduate rule and the general exam rule. The model gave the general one in two of three seeds.
- *Incomplete answers.* In `tek-003` and `tek-050` the model left out one of two required facts in every seed. These six answers are wrong only under the strict rule of the judge.
- *A negation is lost.* In `tek-022` the article says that a new document is **not** issued. The model wrote that it is issued in two of three seeds.
- *Single failures.* `tek-011`, `tek-014` and `tek-029` were wrong in one seed and correct in the other two.

**When retrieval failed, the model abstained about half of the time.** The gold passage was missing for nine questions, the same nine in every seed because retrieval is deterministic:

| Outcome in all three seeds | Questions |
|---|---|
| Abstained | 5 (`tek-005`, `010`, `018`, `021`, `025`) |
| Gave a wrong number from a similar rule | 3 (`tek-015`, `023`, `035`) |
| Correct, because another passage states the same fact | 1 (`tek-039`) |

The three wrong answers are the more serious failure for a user, because they look like normal answers. In each of them the model took a percentage or a minimum from a neighbouring rule.

## Error sources: the gold-passage test

To separate retrieval errors from model errors, the same model and prompt were also run with only the gold passages on the 84 questions that have them. This is a diagnostic, not a fourth system.

| Accuracy (%) | Naive | Gold passages only | Sign test |
|---|---|---|---|
| Single-hop (42) | 70.6 ± 3.6 | 83.3 ± 2.4 | 1 / 6, p = 0.13 |
| Multi-hop (42) | 26.2 ± 4.1 | 59.5 ± 2.4 | 1 / 15, p < 0.001 |

Even with the right passages, the model failed on 17% of single-hop and 40% of multi-hop answers. The next table combines both runs for each failed answer of Naive RAG.

| Source of Naive RAG's errors (three seeds) | Single-hop | Multi-hop |
|---|---|---|
| Evidence missing, correct with gold passages (retrieval) | 14 | 35 |
| Evidence present, correct with gold passages alone (distraction) | 8 | 11 |
| Evidence present, wrong with gold passages (model) | 5 | 14 |
| Evidence missing, wrong with gold passages (both) | 10 | 33 |
| Total | 37 | 93 |

**Evidence was missing in 92 of 130 errors, but better retrieval alone would not repair all of them.** With the gold passages, 49 of the 92 became correct and 43 stayed wrong. In `tek-021` and `tek-025` the model abstained in every seed even with the gold passage, in which the relevant sentence is one clause of a long article.

Each comparison uses one sampled answer per seed, so small differences between the groups should not be interpreted. The gold-passage run is also not a strict upper limit: Naive RAG answered `tek-044` correctly in every seed, while the model given only the gold passage was wrong every time. Removing the three questions with incomplete labels lowers the retrieval group from 49 to 43 and does not change the picture.

For multi-hop questions, one search returned both gold passages for 18 of 42 questions, one for 13 and none for 11. A single search is therefore a clear limit there. The multi-hop errors themselves are read one by one in [hata-analizi-sql-cok-adimli.md](hata-analizi-sql-cok-adimli.md) (in Turkish).

## Error analysis: unanswerable questions

The WP3 section counts an answer as an abstention only if it contains the fixed sentence. Some answers refuse in other words, which the judge recognizes:

| 129 runs per system (43 questions, three seeds) | Naive | Advanced | Agentic |
|---|---|---|---|
| Fixed abstention sentence | 121 | 124 | 95 |
| Other answers the judge accepted as "no answer" | 2 | 1 | 18 |
| Invented an answer | 6 | 4 | 16 |
| Questions with an invented answer | 2 | 2 | 7 |

Claude had read the same answers before the judge's verdicts were available and agreed on all but one: an agent answer to `cevaplanamaz-027` that states a minimum grade, which the judge accepted as "no answer". The judge made the same kind of mistake on one synthetic answer, so it may slightly undercount inventions.

- **The agent invented answers more often, in the direction of H3,** but the gap is much smaller than the abstention sentence alone suggests (87.6% abstention instead of 73.6%), and it is not significant.
- **Fixed pipelines fail when a passage is close to the question.** For `cevaplanamaz-004` both gave the date of the same exam period in a different year, in all three seeds.
- **SQL adds a new kind of invention.** Eight of the agent's 16 invented answers came from a query that ran without error but asked for something else, and one followed a failed query. In `cevaplanamaz-007` it counted rows in the exam table, got 0 and reported that no student received a certain grade. The database has no grades. In `cevaplanamaz-040` it returned the exam room of another department's course with the same name.

H3 assumed that the agent keeps searching until something looks like an answer. That is not what we saw. It made about one tool call per question, and in 28 of the 129 runs it abstained without calling any tool, so some of its correct abstentions were not based on a search.

## Additional trial: questions in student language

The questions are written in correct, formal Turkish. To see whether this matters, Claude rewrote the 30 development questions the way a student might type them on a phone: lower case, no Turkish characters or punctuation, with typos, abbreviations and colloquial wording. The gold answers stayed the same, and the judge saw the original question. This was tried **only on the development set**, so the numbers cannot be compared with the test results above. No person has checked the rewritten questions.

| Development accuracy (%), 30 questions, three seeds | Naive | Advanced | Agentic |
|---|---|---|---|
| Original wording | 50.0 ± 3.3 | 53.3 ± 0.0 | 55.6 ± 3.8 |
| Student wording | 46.7 ± 0.0 | 57.8 ± 1.9 | 50.0 ± 3.3 |
| Sign test (majority of three seeds) | p = 1.0 | p = 1.0 | p = 0.75 |

No system changed significantly, but 30 questions can only reveal large effects. The largest change was in the agent's SQL questions, from 15 to 3 correct answers out of 21. These are only seven questions (p = 0.13), so this is something to test, not a finding.

## Limitations

- The questions and gold answers were written by Claude and then checked by the team. The readings in the error analysis are also Claude's and have not been checked by a person.
- The accuracy and faithfulness verdicts come from a judge model. Its accuracy verdicts were checked on 50 test answers, labelled by Claude and then checked by a team member. Its faithfulness verdicts were not checked by a person.
- 14 of the 170 test questions rely on a passage that is also gold evidence for a development question, and 10 on a passage used by one of the 42 public trial questions (18 different test questions in total). No test question or gold answer was used to tune a system.
- The embedding model was chosen partly on all 200 HotpotQA questions, including the 180 that later formed the HotpotQA test set. All three systems use the same embedding model, so this does not favour one of them, but the absolute HotpotQA scores may be slightly optimistic.
- Evidence recall counts only the labelled passages. Because some labels are incomplete (`tek-039`, `cok-033`, `cok-041`), the reported recall is slightly too low.
- With 42 or 43 questions per type, differences of a few points cannot be detected.
- The database contains real course and exam data. Only the classroom capacities are synthetic, although the proposal planned a fully synthetic database.
- Contextual retrieval was evaluated only for retrieval, not for answers.

## Reproduction

Answers: commit `60a6364` (branch `eren`), server `python scripts/serve_llama.py`, seeds 0, 1 and 2. Question file: SHA-256 starts with `97726f01`; it is not in the public repository.

| Result | Command | Output |
|---|---|---|
| Data checks | `python scripts/check_data.py` | `data/processed/kalite_raporu.md` |
| Question checks | `python scripts/check_questions.py data/questions/ytu_rag_qa.jsonl` | terminal |
| Embedding comparison | `python scripts/eval_search.py --model e5-large` (and `bge-m3`) | table in `README.md` |
| Contextual retrieval | `python scripts/eval_contextual.py --split test --advanced --out data/runs/contextual-test.json` | `contextual-test.json` |
| Naive RAG runs | `python scripts/run_ytu.py --tag q4 --split test` | `data/runs/naive-ytu-test-q4-s*.jsonl` |
| Gold-passage runs | `python -m rag.oracle calistir --split test --seed S --out ...` | `data/runs/oracle-ytu-test-q4-s*.jsonl` |
| Evidence, abstention, verdicts by evidence | `PYTHONPATH=. python scripts/analiz_wp1.py` | `data/runs/analiz-wp1.txt` |
| Accuracy | `python -m rag.judge puanla --split test data/runs/{naive,advanced,agentic}-ytu-test-q4-s?.jsonl`, then `rapor` with the same files and `--details data/judge/ayrinti-test-asil.jsonl` | `rapor-test-asil.txt` |
| Sign tests and pass³ per type | majority of three seeds, from the details file | `ek-test-asil.txt` |
| Agreement of judge and Claude | `python -m rag.judge uyum --split test elle-claude-test-50.csv` | terminal |
| Error sources | `python -m rag.oracle kaynak --split test data/runs/naive-ytu-test-q4-s*.jsonl --details ...` | `kaynak-test.txt`, `ek-test-oracle.txt` |
| Naive RAG, 7 passages | the accuracy commands with `k7=data/runs/naive-k7-ytu-test-q4-s?.jsonl` | `rapor-test-k7.txt`, `ek-test-k7.txt` |
| Student wording (development) | `rag.judge rapor` on the original and rewritten development runs | `rapor-dev-ogrenci.txt`, `ek-dev-ogrenci.txt` |
| Faithfulness | `python -m rag.baglilik puanla --split test ...`, then `rapor --details ... --out ...` | `baglilik-ayrinti-test-shepsi.jsonl` |

Code, questions, experiments and this draft were produced with Claude and must be listed in the AI usage statement.
