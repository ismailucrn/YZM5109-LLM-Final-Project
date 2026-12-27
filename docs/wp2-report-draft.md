# WP2 report section (draft)

Draft for the group report. Every number comes from a saved run; commands and files are listed at the end. Accuracy on YTÜ questions is the verdict of the LLM judge described in the WP1 section, which has not been validated by people yet. The causes in the SQL error analysis were labelled by Claude while reading the traces, and no person has checked them yet. Test questions are referred to by id because the repository is public.

## The SQL database

Class times, exam dates and classrooms are stored in a SQLite database and not in the searchable documents. It has seven tables: courses (98 rows), curriculum (303), timetable (81), exams (115), classrooms (18), classroom use (139) and the academic calendar (129). The academic calendar is an exception to the separation: calendar documents are also searchable as text.

The proposal planned a small synthetic database. Ours contains **real, public** course and exam data; only the classroom capacities are synthetic.

The data keep the wording of their sources, and this matters for the results. The same course is called "Fizik 1" in the timetable and "Fizik I" in the exam table. Graduate courses have the level "Yüksek Lisans" in both tables, while the academic calendar uses "Lisansüstü". Lecturers are stored with their academic titles.

## Agentic RAG

The agent is a ReAct loop [1] with two LangGraph nodes, one for the model and one for the tools. In each step the model either calls tools or writes the final answer. Nothing in the code decides which tool is used.

| Tool | What it does |
|---|---|
| `search_docs(query)` | The same dense top-5 search as Naive RAG |
| `sql_query(sql)` | One read-only SELECT query, at most 30 rows |
| `get_date()` | A fixed date, so that answers do not depend on the day of the run |

The loop ends when the model answers without calling a tool. It also ends when the model repeats earlier calls, reaches eight LLM calls, or has received about 40,000 characters of tool output; the model is then asked for a final answer without tools. The prompt is the common answer prompt plus three sentences: documents are reached through tools, tools should be called before answering, and they may be called several times. Because `search_docs` is the search used by Naive RAG, a difference on document questions comes from the agent's decisions and not from a better index.

**SQL safety.** The database is opened read-only, every operation other than reading is rejected, and long queries are stopped. This protection was always on. We therefore did not measure it as a defense with a before and after comparison, as the proposal suggested.

**Error messages with hints.** When a query fails, the message lists the real columns of the tables in the query. Two mistakes that would otherwise pass silently are also rejected: subtracting dates stored as text, and filtering `donem`, `seviye` or `sinav_turu` by a value that does not exist. These hints exist only in Agentic RAG and work in its favor, so they should be read as part of that system.

**Choices made on development questions.** We also tried putting the same hints into the tool description. The model then used SQL less often, so they were kept out of it. A rule that rejects a first answer given without any tool call was tried and left off, because no clear gain was seen. These trials used an earlier server setting that sometimes corrupted tool calls (see the WP3 section), so we do not report their numbers. The effect of the hints was not measured again with the final setting.

## How the agent used its tools

170 YTÜ test questions, three seeds, 510 answers.

| Question type | Answers | First tool: search | First tool: SQL | No tool | More than one tool call |
|---|---|---|---|---|---|
| Single-hop | 126 | 72 | 15 | 39 | 1 |
| Multi-hop | 126 | 70 | 42 | 14 | 12 |
| SQL | 129 | 24 | 105 | 0 | 16 |
| Unanswerable | 129 | 59 | 42 | 28 | 6 |

- **The agent did not work in several steps.** In none of the 510 answers did it search the documents more than once, and only once did it combine search and SQL. It never called `get_date`. 394 answers (77%) used exactly two LLM calls: one for a tool and one for the answer.
- **It often skipped the tools.** 81 answers (16%) were given without any tool call.
- **The step limit was never reached.** 508 answers ended normally and two ended because a call was repeated.

H2 expected the agent to win on multi-hop questions because it can chain retrievals. With this model that behaviour did not occur, and neither did the gain (19.8% correct against 26.2% for Naive RAG, not significant).

## Cost

170 YTÜ test questions, three seeds, mean ± standard deviation over seeds. Requests ran one at a time on the same machine with prompt caching off. Hardware and server settings are in the WP3 section.

| | Naive | Advanced | Agentic |
|---|---|---|---|
| Tokens per question | 2364 ± 1 | 2011 ± 11 | 3219 ± 21 |
| - input | 2327 ± 0 | 1953 ± 9 | 3105 ± 19 |
| - output | 37 ± 1 | 58 ± 2 | 114 ± 2 |
| Longest single request, tokens | 3961 ± 0 | 2863 ± 8 | 4727 ± 208 |
| Mean latency (s) | 2.79 ± 0.03 | 3.94 ± 0.06 | 4.85 ± 0.04 |
| Median latency (s) | 2.79 ± 0.05 | 3.85 ± 0.02 | 4.67 ± 0.08 |
| 95th percentile latency (s) | 4.58 ± 0.10 | 5.34 ± 0.17 | 9.30 ± 0.85 |
| LLM calls | 1.00 | 2.00 | 1.93 ± 0.01 |
| Tool calls | 0 | 0 | 0.93 ± 0.01 |
| Tokens relative to Naive | 1.00 | 0.85 | 1.36 |
| Latency relative to Naive | 1.00 | 1.41 | 1.74 |

| Tokens per question / latency (s) | Naive | Advanced | Agentic |
|---|---|---|---|
| Single-hop | 2209 / 2.59 | 1892 / 3.77 | 3101 / 4.29 |
| Multi-hop | 2288 / 3.21 | 1871 / 4.15 | 3511 / 5.79 |
| SQL | 2762 / 3.14 | 2178 / 4.11 | 3172 / 5.14 |
| Unanswerable | 2193 / 2.23 | 2097 / 3.73 | 3096 / 4.19 |

- **The agent was the most expensive system for every question type.** Almost all of the extra tokens are input. The instructions, tool descriptions and question alone take about 1,080 tokens, and they are sent again with every call.
- **The averages hide two kinds of answers.** With at least one tool call an answer cost 3,620 tokens and 5.55 s; without one, 1,091 tokens and 1.14 s. Skipping the tools makes the agent look cheaper than it is when it works. On HotpotQA, where it skipped them most of the time, it even used fewer tokens than Naive RAG (420 against 715, WP3 section).
- **Advanced RAG used the fewest tokens but was slower than Naive RAG,** because it sends three passages instead of five but makes a second LLM call and runs a reranker.
- **GPU memory does not separate the systems.** The server reserved 6,080 MiB for all three. The longest single request shows better what each design needs from the context window.

## Was the extra cost worth it?

Accuracy is taken from the WP1 section, where the standard deviations and significance tests are reported. Tokens and seconds per correct answer are the mean cost divided by the accuracy. "Naive, 7 passages" is Naive RAG with about the same token budget as the agent.

| | Naive | Advanced | Agentic | Naive, 7 passages |
|---|---|---|---|---|
| Accuracy, all 170 questions (%) | 48.6 | 50.4 | 41.2 | 48.0 |
| Tokens per question | 2364 | 2011 | 3219 | 3321 |
| Tokens per correct answer | 4,860 | 3,990 | 7,810 | 6,920 |
| Seconds per correct answer | 5.7 | 7.8 | 11.8 | 7.9 |
| Accuracy without SQL questions (%) | 64.3 | 66.7 | 47.0 | 63.8 |
| Tokens per correct answer without SQL questions | 3,470 | 2,930 | 6,880 | 4,910 |

**For this model the answer to the research question is no, except where the SQL tool was needed.**

- *Single-hop:* the agent was clearly less accurate than both fixed pipelines (32.5% against 70.6% and 77.0%) and used more tokens than either.
- *Multi-hop:* it cost 1.5 times the tokens of Naive RAG, and no gain was shown.
- *SQL:* it answered 24.0% of the questions against 2.3%. This is the value of a tool that the other systems do not have. It does not show that an agent's control flow is better, and 24% is too low for practical use.
- *Unanswerable:* it was not significantly different from the others, at a higher cost.

Spending the same number of tokens on more passages did not help either: Naive RAG with seven passages was as accurate as with five. A system that sends only timetable and exam questions to SQL and everything else to a fixed pipeline might combine the strengths, but we did not test one.

## Error analysis: SQL questions

43 test questions, three seeds, 129 answers. The judge decides whether an answer is correct. It accepts an answer only if it gives everything the question asks for. Each failed answer has one label for its first decisive problem.

| Outcome | Answers | Questions affected |
|---|---|---|
| Correct | 31 (24%) | 16 |
| Filter value differs from the stored value | 34 (26%) | 18 |
| Wrong tool: SQL was never called | 23 (18%) | 10 |
| Value searched in the wrong column | 12 (9%) | 6 |
| Query ran but did not ask for everything needed | 12 (9%) | 7 |
| Error message not repaired | 11 (9%) | 6 |
| Needed rows returned, answer wrong or incomplete | 6 (5%) | 4 |

Four questions were correct in all three seeds and 27 in none.

Claude had labelled the same answers without seeing the judge's verdicts, and counted 37 as correct. The two readings differ on eight answers. The judge rejected seven that lack a detail, such as a start or end time or the course codes, or that hedge a correct conclusion, and it accepted one that Claude had rejected. The table uses the judge's verdicts, so that it agrees with the accuracy table in the WP1 section. With the seven answers the accuracy would be 29.5%.

**Writing valid SQL was not the main problem; matching the data was.** In 46 answers the query was valid but looked for a value that is not stored that way, or in a column that does not hold it:

- *Level.* In 11 answers on five questions the agent wrote `seviye = 'Lisansüstü'`, where the timetable and exam tables say "Yüksek Lisans". We ran the same final queries again with only this word changed, and 10 of the 11 returned rows. Our own check should have caught this. It accepts any value that occurs in some table, and "Lisansüstü" occurs in the academic calendar.
- *Lecturers.* Nine answers on three questions compared the lecturer's name without the academic title, so nothing matched.
- *Course names.* The agent misspelled a name, invented a course code, or used the timetable's spelling in the exam table (`sql-036`, `sql-046`).
- *Columns.* A classroom code was searched as a course code in every seed of `sql-020` and `sql-038`.

**An empty result was taken as an answer.** The last query returned zero rows in 40 answers. In 38 of them the agent said that the information is not in the documents, and it never wrote a new query after an empty result. A count of zero is worse, because it looks like a fact: in `sql-020` and `sql-034` the agent reported that there were no exams or no courses.

**Hints repaired queries but seldom answers.** 34 of 129 queries were rejected, most often because of an ambiguous column name (16). Of the 23 answers with a rejected query, 12 reached a query that ran, but only 3 were correct. In `sql-047` the agent joined a table that does not exist, in every seed. The error message has no hint for this case.

**The wrong tool.** In 23 answers the agent searched the documents for exam information that is only in the database. The searchable academic calendar gives the exam period, so several answers offered the period instead of the date (`sql-030`), or claimed that there was no exam on that day (`sql-045`).

**What this suggests.** The most promising changes are to show the stored values of each column, to treat an empty result as a reason to try again, and to match names loosely. None of them was tried. The errors were found on test questions, so the system was not changed afterwards.

## Limitations

- The judge has not been validated by people, and the causes in the SQL error analysis come from one reading by Claude. A blind check of 20 answers by a group member is prepared but not done.
- Costs per correct answer inherit the uncertainty of the judge and were not tested for significance.
- Only the agent has an SQL tool. Its results on SQL questions show the value of the tool and should be reported separately from the comparison of architectures.
- The hints were written after reading errors on seven development SQL questions, and they do not cover the most common error on the test questions.
- One small model at 4 bits was tested. A larger model may use the tools differently.
- Latency was measured on one laptop with one request at a time and does not describe a server under load.
- The optional multi-agent system was not built.

## Reproduction

Answers: commit `60a6364` (branch `eren`), server `python scripts/serve_llama.py`, seeds 0, 1 and 2.

| Result | Command | Output |
|---|---|---|
| Agent runs | `python scripts/run_ytu.py --tag q4 --split test` | `data/runs/agentic-ytu-test-q4-s*.jsonl` |
| Cost tables | `python -m rag.efficiency tablo data/runs/{naive,advanced,agentic}-ytu-test-q4-s*.jsonl --questions data/questions/ytu_rag_qa.jsonl` | `data/runs/verimlilik-ytu-test-q4.md` |
| Tool use, SQL error analysis, cost per correct answer | `PYTHONPATH=. python scripts/analiz_wp2.py` | `data/runs/analiz-wp2.txt` |
| Accuracy | commands in the WP1 section | `data/judge/ayrinti-test-asil.jsonl` |

Code, experiments, labels and this draft were produced with Claude and must be listed in the AI usage statement.

## References

[1] S. Yao et al., "ReAct: Synergizing Reasoning and Acting in Language Models," in *Proc. ICLR*, 2023. arXiv:2210.03629.
