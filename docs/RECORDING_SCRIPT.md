# 2-minute demo: recording script

About 280 spoken words, which takes 2 minutes at a calm pace. Don't read it word for word. Say it in your own words.

## Before you press record
- [ ] Start the app: `.venv\Scripts\python.exe -m streamlit run app.py`, then open http://localhost:8501
- [ ] Ask one throwaway question first, so the app is warmed up and you know the Gemini quota is fine
- [ ] Refresh the page so the chat is empty
- [ ] Browser zoom 110-125% (Ctrl +) so the text is readable in the video; close other tabs
- [ ] Turn off notifications (Windows: Focus / Do not disturb)
- [ ] Keep these questions in Notepad to copy-paste (no typing mistakes on camera):
  - `What are the core courses in Semester VII of AI-DS?`
  - `sem 7 ka hall ticket kab milega?`
  - (Hostel fee: use the example button)

## The script

| Time | On screen | What you say |
|---|---|---|
| 0:00-0:15 | Ask tab, empty | "Hi, I'm [name] from AI-DS. Students keep asking the same questions about syllabus, exams and internships. The answers are buried in long PDFs, and a normal chatbot just makes things up. So I built an assistant that answers **only** from department documents and shows the page." |
| 0:15-0:40 | Paste the **core courses** question. Open "Show the source passages" | "Here's a real question. It answers, and every answer shows the document and page number. I can open the exact passage and the matching words are highlighted. In my first version this question failed: search ranked this table 52nd. Adding stemming and abbreviations like PC for core fixed it." |
| 0:40-0:55 | Paste the **Hinglish** question | "Students don't always type in English. This works too, because I map 'sem 7' to 'Semester VII'." |
| 0:55-1:15 | Click **Hostel fee**. Open the draft email | "This is the important part: the hostel fee isn't in any document, so it **refuses** instead of guessing. It drafts an email that the student reads and sends themselves. A human stays in control." |
| 1:15-1:40 | **Evaluation results** tab, slowly scroll the cards and the table | "I tested it on 30 questions, including 5 it must refuse. 29 out of 30 were fully correct and all 5 refusals were right. I also read every answer by hand, and found a case the automatic check passed: the model invented a teacher's full name from the initials SS. I added a rule against that and re-tested." |
| 1:40-1:55 | **Faculty view** tab | "Staff can see the questions it couldn't answer, which shows what information is missing from the website." |
| 1:55-2:05 | Back to the header | "Next I'd add semantic search and the academic calendar. Thank you." |

## Recording tools (free)
- **Snipping Tool** (Windows 11): open it, click the video camera icon, then *New*, and select the browser window.
  Speak into the laptop mic in a quiet room.
- Or **OBS Studio** if you want your face in a corner (optional).

## After recording
- Watch it once. Check the text is readable and the sound is clear.
- Upload to **YouTube as Unlisted** or **Google Drive** (sharing set to "anyone with the link"), and test the link in a
  private window.
- Put the link in `docs/WRITEUP.md` and the README, then rebuild the PDF: `.venv\Scripts\python.exe build_writeup_pdf.py`
