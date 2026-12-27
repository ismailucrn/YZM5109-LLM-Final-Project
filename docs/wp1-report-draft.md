# WP1 report section (draft)

Draft for the group report. Every number comes from a saved run or measurement; commands and files are listed at the end. YTÜ answer accuracy and faithfulness are still being scored: their places are marked **[PENDING]**, with the command that fills them. Preliminary development trials made with an earlier server setting are not reported here. Test questions are referred to by id because the repository is public.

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

**The questions and gold answers were written by Claude, not by hand as the proposal planned.** Claude then checked them a second time: document answers against their passages, SQL answers against the original timetable and exam files, and unanswerable questions with a keyword search over all data. Two questions were corrected. **No question has yet been checked by a person.** A script verifies the format, the passage identifiers and that every SQL query runs.

After the test run, Claude checked all 200 gold answers once more and found no wrong one. In a few questions, however, the list of gold passages is incomplete. In three of them this affects the saved runs: a system retrieved an unlabelled passage that contains all (`tek-039`) or part (`cok-033`, `cok-041`) of the needed evidence. The question file was left unchanged because the final runs used it.

## Naive RAG

Naive RAG embeds the question, retrieves the five most similar passages and makes one LLM call. The prompt tells the model to use only the given documents, to answer briefly in Turkish, and to write a fixed sentence ("Bu bilgi belgelerde yok.") when the answer is not there. Advanced RAG uses the same prompt with one added sentence. Every run stores the retrieved passages, the messages, the answer, the token counts and the latency.

The proposal planned to serve Qwen2.5-7B-Instruct with vLLM. **We used a 4-bit version (GGUF, q4_k_m) with llama.cpp instead.** The hardware, server and sampling settings are the same for all systems and are given in the WP3 section. The results should not be read as results of the full-precision model.

## Measuring accuracy: the LLM judge

A judge model sees the question, the gold answer and the system's answer, and returns one of three verdicts: correct, wrong, or no answer. There is no partial credit: if a question asks for two things, both must be right. For unanswerable questions "no answer" is the correct verdict. The judge does not see which system wrote the answer, and identical answers to the same question are scored once. The fixed abstention sentence is counted as "no answer" without calling the judge.

The judge is Gemma 4 12B (4-bit), from a different model family than the system under test. Its instructions were written and revised only on development questions. Two checks were made before the test answers were scored:

| Check | Agreement |
|---|---|
| Development answers of the final runs, compared with Claude's own reading | 128 of 130 |
| Synthetic answers written by Claude with a known verdict | 45 of 48 |
| Test answers labelled by people (about 50) | **[PENDING: agreement and Cohen's kappa, `rag.judge uyum --split test`]** |

The first two checks do not establish that the judge is reliable, because Claude wrote the questions, the instructions and the comparison labels. Only the third one does.

**Faithfulness** is measured separately. The judge splits an answer into claims and must quote a passage for each one, without seeing the gold answer. Code checks that the quotes occur in the documents. An answer is unfaithful if any claim is unsupported.

## Accuracy on YTÜ-RAG-QA

170 test questions, three seeds, mean ± standard deviation (%).

| Question type | Naive | Advanced | Agentic | Naive, 7 passages |
|---|---|---|---|---|
| Single-hop (42) | **[PENDING]** | **[PENDING]** | **[PENDING]** | **[PENDING]** |
| Multi-hop (42) | **[PENDING]** | **[PENDING]** | **[PENDING]** | **[PENDING]** |
| SQL (43) | **[PENDING]** | **[PENDING]** | **[PENDING]** | **[PENDING]** |
| Unanswerable (43) | **[PENDING]** | **[PENDING]** | **[PENDING]** | **[PENDING]** |
| All (170) | **[PENDING]** | **[PENDING]** | **[PENDING]** | **[PENDING]** |
| All without SQL (127) | **[PENDING]** | **[PENDING]** | **[PENDING]** | **[PENDING]** |
| Correct in all three seeds (pass³) | **[PENDING]** | **[PENDING]** | **[PENDING]** | **[PENDING]** |
| Unfaithful answers, share of all questions (seed 0) | **[PENDING]** | **[PENDING]** | **[PENDING]** | not planned |

**[PENDING: sign tests between systems, and what the table says about H1, H2 and H3.]** The row without SQL is needed because only the agent has the SQL tool. An advantage on SQL questions shows the value of the tool, not of the agent's control flow.

## Error analysis: single-hop questions

This part describes Naive RAG and is based on the saved answers, which Claude read. The number of wrong answers will come from the judge.

**When retrieval worked, the model always answered.** The gold passage was among the five for 33 of 42 questions. In those 99 runs the model never used the abstention sentence. Two kinds of mistakes were seen:

- *Similar rules are mixed up.* In `tek-031`, about a deadline for graduate students, the passages contained both the graduate rule and the general exam rule. The model gave the general one in two of three seeds.
- *A negation is lost.* In `tek-022` the article says that a new document is **not** issued. The model wrote that it is issued in two of three seeds.

**When retrieval failed, the model abstained about half of the time.** The gold passage was missing for nine questions, the same nine in every seed because retrieval is deterministic:

| Outcome in all three seeds | Questions |
|---|---|
| Abstained | 5 (`tek-005`, `010`, `018`, `021`, `025`) |
| Gave a wrong number from a similar rule | 3 (`tek-015`, `023`, `035`) |
| Correct, because another passage states the same fact | 1 (`tek-039`) |

The three wrong answers are the more serious failure for a user, because they look like normal answers. In each of them the model took a percentage or a minimum from a neighbouring rule.

**Gold-passage test.** To separate retrieval errors from model errors, the same model and prompt were also run with only the gold passages. In two single-hop questions (`tek-021`, `tek-025`) the model still abstained in every seed. In both, the relevant sentence is one clause inside a long article.

| Source of Naive RAG's errors (three seeds) | Single-hop | Multi-hop |
|---|---|---|
| Evidence missing, correct with gold passages (retrieval) | **[PENDING]** | **[PENDING]** |
| Evidence present, correct with gold passages alone (distraction) | **[PENDING]** | **[PENDING]** |
| Evidence present, wrong with gold passages (model) | **[PENDING]** | **[PENDING]** |
| Evidence missing, wrong with gold passages (both) | **[PENDING]** | **[PENDING]** |

For multi-hop questions, one search returned both gold passages for 18 of 42 questions, one for 13 and none for 11. A single search is therefore a clear limit there.

## Error analysis: unanswerable questions

The WP3 section counts an answer as an abstention only if it contains the fixed sentence. Some answers refuse in other words. Claude read all 47 answers to unanswerable questions that lack the sentence:

| 129 runs per system (43 questions, three seeds) | Naive | Advanced | Agentic |
|---|---|---|---|
| Fixed abstention sentence | 121 | 124 | 95 |
| Refused in other words, or gave no usable answer | 2 | 1 | 17 |
| Invented an answer | 6 | 4 | 17 |
| Questions with an invented answer | 2 | 2 | 8 |

These are Claude's readings, not judge verdicts. In a few of the agent's 17 refusals the text also adds a guess.

- **The agent invents answers more often, as H3 expects,** but the gap is smaller than the abstention sentence alone suggests. **[PENDING: confirmation by the judge.]**
- **Fixed pipelines fail when a passage is close to the question.** For `cevaplanamaz-004` both gave the date of the same exam period in a different year, in all three seeds.
- **SQL adds a new kind of invention.** Eight of the agent's 17 invented answers came from a query that ran without error but asked for something else, and one followed a failed query. In `cevaplanamaz-007` it counted rows in the exam table, got 0 and reported that no student received a certain grade. The database has no grades. In `cevaplanamaz-040` it returned the exam room of another department's course with the same name.

H3 assumed that the agent keeps searching until something looks like an answer. That is not what we saw. It made about one tool call per question, and in 28 of the 129 runs it abstained without calling any tool, so some of its correct abstentions were not based on a search.

## Limitations

- The questions, the gold answers and the readings in the error analysis were produced by Claude. No person has checked them yet.
- 14 of the 170 test questions rely on a passage that is also gold evidence for a development question.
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
| Evidence, abstention, lists of answers read | `PYTHONPATH=. python scripts/analiz_wp1.py` | `data/runs/analiz-wp1.txt` |
| Accuracy **[PENDING]** | `python -m rag.judge puanla --split test ...`, then `python -m rag.judge rapor --split test ... --details data/judge/ayrinti.jsonl` | |
| Error sources **[PENDING]** | `python -m rag.oracle kaynak --split test data/runs/naive-ytu-test-q4-s*.jsonl --details data/judge/ayrinti.jsonl` | |
| Faithfulness **[PENDING]** | `python -m rag.baglilik puanla --split test ...`, then `rapor` | |

Code, questions, experiments and this draft were produced with Claude and must be listed in the AI usage statement.
