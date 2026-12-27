# AI Usage Log

YZM5109 Large Language Models, final project. Group: Mert Metin (WP2), İsmail Uçuran (WP1), Yaşar Eren Kahraman (WP3).

Each entry gives the tool, the purpose, the key prompt and how the output was checked. It is based on the work journals in `docs/*-gunluk.md` (Turkish).

- **Tools.** Claude Code (Opus 5.6) for code, experiments, analysis and text. Claude Haiku for the passage descriptions of contextual retrieval. Gemma 4 12B (4-bit) as the LLM judge. Qwen2.5-7B-Instruct is the model under study and is not listed as an assistant.
- **Extent.** Claude wrote most of the code, all 200 YTÜ-RAG-QA questions and gold answers, the error labels and the drafts of the report.
- **Checks.** Unless an entry says otherwise, the checks were automatic (tests, scripts) or were done by Claude. They are not human validation.
- **Prompts.** In Mert's section the prompts in quotation marks are the original short requests, some of them chosen from options that Claude suggested. The other prompts are summaries.

## Checks done by people

- **27 December 2026, the group:** the 200 questions and their gold answers (stated by İsmail in `docs/ismail-gunluk.md` and confirmed by Mert). Decisions per question were recorded only for the sample below.
- **27 December 2026, Mert:** random sample of 45 of the 170 test questions, compared with the gold passages or the query results. 44 were marked correct and 1 unclear (`tek-023`). Claude drew the sample and prepared the checklists.
- **27 December 2026, İsmail:** read the 50 test answers used to check the judge, after Claude had labelled them, and agreed with all of Claude's labels. This is not an independent set of labels.
- Not checked by a person, as far as recorded: the judge's remaining verdicts, the faithfulness verdicts and the error labels.

## Mert Metin (WP2: Agentic RAG, SQL, efficiency)

1. **25 December, Claude Code.** Purpose: review of the repository and open work. Prompt: "Ne durumdayız, bana kalan işler ne" (Where are we, what is left for me). Check: SHA-256 of the data package, the 22 existing tests.
2. **25 December, Claude Code.** Purpose: Agentic RAG, its tools and tests. Prompt: "Agentic RAG'i yaz" (Write the Agentic RAG). Check: 51 unit tests, smoke test with a 1.5B model.
3. **25 December, Claude Code.** Purpose: trial with the 7B model. Prompt: "7B ile dene" (Try it with 7B). Check: counts from the run records, 5 seeds.
4. **25-26 December, Claude Code.** Purpose: comparison of a changed instruction with a forced tool call. Prompt: "İkisini karşılaştır" (Compare the two). Check: 52 unit tests, 3 seeds. An unexpected result was traced in the records, and an invalid first trial was found and repeated.
5. **26 December, Claude Code.** Purpose: merge of İsmail's branch, development/test option. Prompt: "İsmail'in işini al" (Take İsmail's work). Check: 74 unit tests.
6. **26 December, Claude Code.** Purpose: efficiency table and GPU measurement. Prompt: "Verimlilik tablosu" (Efficiency table). Check: 81 unit tests, comparison with an earlier count, measurement on a real server.
7. **26 December, Claude Code.** Purpose: measurement and provisional scoring on the 30 development questions. Prompt: "ytu_rag_qa.jsonl bunu ekledim" (I added this file). Check: SHA-256 of the question file, scoring with hidden system names.
8. **26 December, Claude Code.** Purpose: fixing SQL errors with development questions. Prompt: "SQL'i düzelt" (Fix the SQL). Check: 87 unit tests, 8 variants with 3 seeds, old queries run again.
9. **27 December, Claude Code.** Purpose: WP2 report draft and SQL error analysis. Prompt: "WP2 bölümünü yaz" (Write the WP2 section). Check: labels compared automatically with the records, efficiency table produced again, 99 unit tests.
10. **27 December, Claude Code.** Purpose: judge results in the WP2 draft. Prompt: "WP2'yi tamamla" (Complete WP2). Check: labels compared automatically with those in İsmail's script.
11. **27 December, Claude Code.** Purpose: joint IEEE report and speaking notes. Prompt: "Önce konuşma metnin ve soru-cevapların, ardından tek rapor" (First the talk and Q&A, then one report). Check: numbers matched automatically with the three drafts, references verified on arXiv, doi.org and the publishers' pages.
12. **27 December, Claude Code.** Purpose: checklists for the manual check of questions. Prompt: "Neleri kontrol etmem gerekli söyle ben yapacağım" (Tell me what to check, I will do it). Check: Mert filled in the checklists. Claude first wrote that the unclear question could not affect any verdict, found this unsupported and corrected it.
13. **27 December, Claude Code.** Purpose: submission package and this log. Prompt: "Zip'i hazırla" (Prepare the zip). Check: the package was unpacked into an empty folder, and the tests and evaluation commands were run there.

## İsmail Uçuran (WP1: data, Naive RAG, questions, judge)

Compiled by Claude from İsmail's journal, which records the requests only partly, and approved by İsmail.

1. **22 December, Claude Code.** Purpose: scripts that download, clean and split the YTÜ documents, the SQLite database and the HotpotQA subset. Prompt: not recorded. Check: 28 automatic data checks.
2. **24 December, Claude Code.** Purpose: shared retrieval and Naive RAG. Prompt: not recorded. Check: unit tests, comparison of two embedding models on 42 trial questions and 200 HotpotQA questions.
3. **24 December, Claude Haiku (Claude Code subagents).** Purpose: short descriptions of 799 passages for contextual retrieval. Prompt: `scripts/baglam_talimati.md`. İsmail asked for Haiku or Sonnet. Check: a sample of the first 41 was read, numbers were compared automatically with the documents. Not all texts were read.
4. **25 December, Claude Code.** Purpose: project guide for the group's AI agents (`AGENTS.md`) and the data package. Prompt: not recorded. Check: SHA-256 list.
5. **26 December, Claude Code.** Purpose: 200 questions with gold answers and evidence. Prompt (summary): write 200 questions, 50 of each type. Check: `scripts/check_questions.py`, keyword search for the unanswerable questions.
6. **26 December, Claude Code.** Purpose: second check of the 200 questions. Prompt (summary): check the questions again. Check: gold passages and the original timetable and exam PDFs. Two questions were corrected.
7. **26 December, Claude Code, Gemma 4 12B.** Purpose: LLM judge, faithfulness measurement and gold-passage test. Prompts: `rag/judge_talimati.md`, `rag/baglilik_talimati.md`. Check: unit tests, 48 and 26 synthetic answers with known verdicts, development questions only.
8. **26-27 December, Claude Code.** Purpose: extra experiments (contextual retrieval, seven passages, student wording). Prompt: not recorded. Check: plans written before the results were seen, 3 seeds, sign tests.
9. **27 December, Gemma 4 12B, Claude Code.** Purpose: accuracy verdicts on the test answers. Prompt: `rag/judge_talimati.md`. Check: Claude labelled 50 answers without seeing the verdicts (48 of 50 agree, kappa 0.92). İsmail decided that Claude labels them, and later read the same 50 answers.
10. **27 December, Claude Code.** Purpose: check of all gold answers after the test run. Prompt: not recorded. Check: all SQL queries run again, 100 document questions compared with the passages. No wrong answer was found.
11. **27 December, Claude Code.** Purpose: WP1 report draft, error analysis of SQL and multi-hop questions, presentation. Prompt: not recorded. Check: numbers recomputed from the records with scripts.

## Yaşar Eren Kahraman (WP3: Advanced RAG, HotpotQA, security)

Prompts are summaries. Translated from the table in `docs/eren-gunluk.md`.

1. **25 December, Claude Code.** Purpose: Advanced RAG, hybrid retrieval, design of the injection experiment. Prompt: do WP3. Check: unit tests, retrieval measured on 42 YTÜ and 200 HotpotQA questions, trial with a 3B model.
2. **25 December, Claude Code.** Purpose: HotpotQA scoring, injection code, preliminary 8-bit runs, first report draft. Prompt: finish WP3 as far as possible without the group. Check: instructions tried on development and trial questions. The 8-bit numbers are not in the final report.
3. **26 December, Claude Code.** Purpose: change to the 4-bit model, batch scripts. Prompt: use the group's common settings. Check: malformed tool calls were found in the records, and the faulty records were set aside.
4. **27 December, Claude Code.** Purpose: fix of the server's sampling order, all final 4-bit runs. Prompt: run the final experiments. Check: files searched for missing and repeated questions, records made with old settings removed.
5. **27 December, Claude Code, Gemma 4 12B.** Purpose: faithfulness verdicts. Prompt: run the scoring İsmail asked for. Check: trial on 17 development answers, SHA-256 of the model file. No person read the verdicts.
6. **27 December, Claude Code.** Purpose: WP3 report draft and error analysis. Prompt: update the draft with the final results. Check: evidence and tool counts recomputed from the raw records, 59 labels read again by Claude.
