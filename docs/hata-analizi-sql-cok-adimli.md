# Hata analizi: SQL ve çok adımlı YTÜ soruları

**Bu analizi 27 Aralık 2026'da Claude yaptı, insan kontrolü yok.** İş bölümünde SQL Mert'in, çok adımlı sorular Eren'in. İkisinin de okuyup kontrol etmesi gerekiyor.

- **Mert:** SQL dökümün zaten `mert` branch'indeki `docs/wp2-report-draft.md` içinde vardı. Judge kararlarını o bölüme işledin, sayılar buradakiyle aynı. **Son rapora SQL bölümü yalnızca bir kez, WP2'den girmeli.** Buradaki, ayrılan 8 cevabın listesi için duruyor.
- **Eren:** Çok adımlı bölüm, `docs/wp3-report-draft.md` içindeki "waits for the judge" cümlesinin yerine geçebilir.
- **Kontrol için:** Etiketler soru numarasıyla `scripts/analiz_hata.py` içinde. Önce çok adımlıdaki `a`-`d` ayrımına bakın, en çok yorum isteyen yer orası.
- Kayıtlar Eren'in 4-bit koşuları (`60a6364`), kararlar Gemma 4 12B. Depo herkese açık olduğu için sorular yalnızca numarayla anılıyor.

Aşağıdaki İngilizce bölümler rapora yapıştırılabilir.

---

## Error analysis: SQL questions

*Analysis by Claude, not yet checked by a person.* 43 test questions, three seeds, 129 agent answers. Correctness is the judge's verdict. The causes were labelled by reading every query, its result and the answer; each failed answer has one label, for its first decisive problem.

| Outcome (agent) | Answers | Questions affected | Judge: wrong / abstained |
|---|---|---|---|
| Correct | 31 (24%) | 16 | |
| Filter value differs from the stored value | 34 (26%) | 18 | 3 / 31 |
| Wrong tool: SQL was never called | 23 (18%) | 10 | 16 / 7 |
| Value searched in the wrong column | 12 (9%) | 6 | 3 / 9 |
| Query ran but did not ask for everything needed | 12 (9%) | 7 | 12 / 0 |
| Error message not repaired | 11 (9%) | 6 | 2 / 9 |
| Needed rows returned, answer wrong or incomplete | 6 (5%) | 4 | 6 / 0 |

**Most failures happened when writing the query, not when choosing the tool or reading the result.** Of the 98 failures, 69 (70%) come from the query, 23 (23%) from the wrong tool and 6 (6%) from reporting a result that was sufficient.

- *The query did not match the data (46 answers).* The agent filtered by a level name that only the academic calendar uses, by a lecturer's name without the academic title, or by a misspelled course name or an invented course code. In every seed of `sql-020` and `sql-038` it searched for a classroom code in the course-code column. The query was valid and returned nothing, or a count of zero, and the agent never tried a second query after an empty result.
- *The query asked for too little or the wrong thing (12).* In `sql-008` the agent did not select the weekday and then wrote that the class takes place every day. In `sql-048` it sorted in the wrong direction in all three seeds and reported the first exam as the last.
- *Correct rows, wrong answer (6).* In `sql-042` the query returned both classrooms in every seed, but the agent assigned them to the wrong terms in two seeds and did not commit to an answer in the third.

**The type of failure decides how harmful it is.** A failed match usually ended in an abstention (40 of 46). When the agent searched the documents instead of the database, it gave a wrong answer in 16 of 23 cases, mostly the general exam period instead of the date of the exam, or a claim that there was no exam.

**The score depends on how strictly completeness is judged.** Seven rejected answers could also be accepted: they leave out a detail such as the end time of a class or the course codes, or state the right conclusion with a hedge. Counting them as correct would raise the accuracy from 24.0% to 29.5%.

**Naive and Advanced RAG have no SQL tool and are not part of this table.** They cannot reach the exam and class times at all. Out of 129 answers each, Naive RAG abstained in 83 and was wrong in 43, Advanced RAG in 87 and 39. Their three "correct" answers each (2.3%) all come from one counting question, `sql-019`. The passages they received do not contain the answer, and the faithfulness check marks all six answers as unsupported. Naive RAG took four course names from an announcement of an entrance exam held in the same room, and three of them are not taught there. The number matched by chance, so the 2.3% does not show any ability to answer SQL questions.

## Error analysis: multi-hop questions (YTÜ)

*Analysis by Claude, not yet checked by a person.* 42 test questions, three seeds, 126 answers per system. Each question needs two gold passages. The table combines the judge's verdicts with the passages that reached the model.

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

**Missing evidence is the main cause in all three systems.** It accounts for 73% of the failures of Naive RAG, 74% for Advanced RAG and 90% for the agent. A single query has to find two different passages, and usually finds one or none. Half of the questions (21 of 42) were not answered correctly in any of the nine runs, and in 16 of these no system ever received both passages.

**The agent did not use the multi-step search that these questions need.** It never searched the documents twice in the same question. In 56 of its 101 failures it did not search them at all: 42 times it only queried the database and 14 times it called no tool. None of the 42 database-only answers was correct. The database was not always a wrong choice, because it holds the dates or credits for some of these questions (for example `cok-002`, `cok-009` and `cok-029`), but the queries failed for the same reasons as in the SQL questions.

**With one passage missing, the fixed pipelines often answered anyway.** When the evidence was incomplete, Naive RAG gave a wrong answer in 45 of 68 failures and Advanced RAG in 44 of 70. A typical case is `cok-016`, which asks for two minimum grades: only one rule was retrieved, and the systems gave its value for both or left the second one out. The agent abstained more often (60 of 91), mainly because it had not looked.

**With both passages present, the model was right only about half of the time:** 29 of 54 answers for Naive RAG and 30 of 54 for Advanced RAG.

- *The two sides are mixed up.* In `cok-042` two different limits are needed. Naive RAG gave one of them for both cases in every seed, and Advanced RAG once added them together.
- *The comparison is not made.* `cok-008` asks which book two courses share. Naive and Advanced RAG listed a different book for each course in every seed, or said that one course has none, although the shared book was in both passages.
- *The answer is not recognized.* In `cok-040` the same minimum appears in two articles. Advanced RAG abstained in all three seeds, while the agent answered correctly in all three.

**When the agent had both passages, it used them well:** 25 of 35 answers were correct. In the same 35 runs Naive RAG also had both passages and was correct in 17. These are only 12 questions, and they were selected by the agent's own behaviour, so this is an observation and not a tested result. It suggests that the agent loses on multi-hop questions because of its search decisions and not because of how it reads the documents.

**For H2** this means that the expected advantage could not appear: the mechanism behind it, several searches that build on each other, was never used.

### Notes for both sections

- The questions, the gold answers and the causes were produced by Claude. The categories require judgement, especially the four under "both passages shown".
- Evidence is counted with the labelled gold passages. Some labels are incomplete, so a few answers counted under "evidence incomplete" had the information from another passage. Besides `cok-033` and `cok-041`, already listed in the WP1 section, this holds for `cok-037`: Naive RAG answered it correctly in all three seeds from an unlabelled article of the graduate regulation.
- In `cok-021` the judge accepted "seven working days" instead of seven days from Advanced RAG and rejected it from Naive RAG. The verdicts were not changed.
- The errors were read on test questions, so no system was changed afterwards.

Reproduction: `PYTHONPATH=. python scripts/analiz_hata.py`, with the run files in `data/runs/`, the verdicts in `data/judge/ayrinti-test-asil.jsonl` and the questions in `data/questions/`.

---

## Mert için: iki SQL etiketlemesinin farkı

`scripts/analiz_wp2.py` 37 doğru sayıyor, judge 31. Yalnızca şu 8 cevapta ayrılıyorlar, geri kalan 121'inde bu dosya Mert'in etiketini kullanıyor:

| Cevap | Mert'in dosyası | Judge | Neden |
|---|---|---|---|
| `sql-002` s2, `sql-017` s2 | doğru | yanlış | Tarih var, saat yok |
| `sql-009` s0, `sql-029` s1 ve s2 | doğru | yanlış | Başlangıç var, bitiş saati yok |
| `sql-014` s0 | doğru | yanlış | Ders adları doğru, kodlar yok |
| `sql-042` s1 | doğru | yanlış | Derslikler doğru, "değişmiş olabilir" diyor |
| `sql-033` s0 | yanlış | doğru | Ders ve saat doğru, cümlede "aynı saatte" de diyor |

Raporda iki ayrı doğruluk sayısı durmasın: judge'ın %24,0'ı ana tabloyla aynı, onu kullanmanızı öneririm.
