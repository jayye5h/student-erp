"""Seed demo past question papers (real PDFs in object storage) and fill attendance gaps for calendar views."""
import asyncio
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import db, new_id, now_iso  # noqa: E402
from storage import init_storage, put_object  # noqa: E402

BANK = {
    "English": ["Read the passage and answer: What does the author suggest about city life?", "Write a formal letter to the Principal requesting a science club.", "Change into reported speech: 'I will finish the work,' said Riya.", "Write a 150-word article on 'Screen time and students'.", "Identify the figure of speech: 'The wind whispered through the trees.'", "Explain the theme of the poem 'The Road Not Taken'.", "Fill in the blanks with suitable determiners.", "Write a diary entry about your first day at a new school.", "Character sketch of the protagonist of your supplementary reader.", "Edit the paragraph and correct the underlined errors."],
    "Hindi": ["निम्नलिखित गद्यांश को पढ़कर प्रश्नों के उत्तर दीजिए।", "'पर्यावरण संरक्षण' विषय पर अनुच्छेद लिखिए।", "संधि-विच्छेद कीजिए: विद्यालय, सूर्योदय।", "मुहावरों का अर्थ लिखकर वाक्य में प्रयोग कीजिए।", "अपने मित्र को जन्मदिन की बधाई देते हुए पत्र लिखिए।", "कविता का भावार्थ अपने शब्दों में लिखिए।", "समास-विग्रह कीजिए और समास का नाम लिखिए।", "विज्ञापन लेखन: पुस्तक मेला।"],
    "Mathematics": ["Find the HCF and LCM of 96 and 404 using prime factorisation.", "Solve: 2x + 3y = 11 and 3x - 2y = 4.", "Find the roots of 2x^2 - 7x + 3 = 0.", "Prove that the tangent at any point of a circle is perpendicular to the radius.", "A ladder 10 m long reaches a window 8 m high. Find the distance of its foot from the wall.", "Find the mean, median and mode of the given frequency distribution.", "Find the sum of the first 25 terms of the AP 7, 10, 13, ...", "A card is drawn from a deck of 52. Find the probability of drawing a king.", "Find the area of a sector of angle 60 degrees in a circle of radius 21 cm.", "If sin A = 3/5, find cos A and tan A."],
    "Science": ["State Ohm's law and draw the V-I graph.", "Balance the equation: Fe + H2O -> Fe3O4 + H2.", "Explain the process of photosynthesis with a labelled diagram.", "Why is the sky blue? Explain scattering of light.", "Differentiate between mitosis and meiosis.", "What is the role of the placenta?", "Explain the working of an electric motor.", "What are acids and bases? Give two examples of each.", "Describe the human digestive system.", "Explain the refraction of light through a glass slab."],
    "Social Science": ["Describe the impact of the Non-Cooperation Movement.", "Explain the features of federalism in India.", "What are the factors affecting the location of industries?", "On the outline map of India, locate the major dams.", "Explain the role of the Reserve Bank of India.", "Describe the causes of the French Revolution.", "What is sustainable development? Give examples.", "Explain the functions of political parties."],
    "Physics": ["A body is projected at 30 degrees with speed 20 m/s. Find its range and maximum height.", "Derive the expression for the time period of a simple pendulum.", "State Gauss's law and find the field due to an infinite charged sheet.", "A convex lens of focal length 20 cm forms an image at 60 cm. Find the object distance.", "Explain the photoelectric effect and Einstein's equation.", "Find the moment of inertia of a ring about its diameter.", "A wire of resistance 10 ohm is stretched to double its length. Find the new resistance.", "Explain Bohr's model of the hydrogen atom."],
    "Chemistry": ["Calculate the molarity of 4 g NaOH dissolved in 250 mL of solution.", "Explain hybridisation in CH4 and C2H4.", "Write the IUPAC names of the given organic compounds.", "Explain Le Chatelier's principle with an example.", "Describe SN1 and SN2 mechanisms.", "Calculate the pH of a 0.001 M HCl solution.", "Explain the periodic trends in ionisation enthalpy.", "Write the products of the given reactions and name the reactions."],
    "Biology": ["Describe the structure of a nephron.", "Explain Mendel's law of independent assortment.", "Draw and label the structure of a human heart.", "Explain the light reactions of photosynthesis.", "What are the causes and effects of biodiversity loss?", "Describe the menstrual cycle.", "Explain DNA replication.", "Differentiate between C3 and C4 plants."],
    "Mental Ability": ["Find the next number: 2, 6, 12, 20, 30, ?", "If CAT is coded as DBU, how is DOG coded?", "Find the odd one out: Square, Rectangle, Triangle, Cube.", "A is B's brother. C is A's mother. How is C related to B?", "Count the triangles in the given figure.", "Arrange the words in a meaningful order."],
    "Data Structures": ["Explain time complexity with Big-O for insertion in arrays and linked lists.", "Write an algorithm to reverse a singly linked list.", "Construct a BST from 50, 30, 70, 20, 40, 60, 80 and give its inorder traversal.", "Explain heap sort with an example.", "Differentiate BFS and DFS with a graph example.", "Explain hashing and collision resolution.", "Implement a stack using two queues.", "Explain AVL tree rotations."],
    "Database Management Systems": ["Draw an ER diagram for a library management system.", "Normalise the given relation up to BCNF.", "Write SQL queries for the given employee schema.", "Explain ACID properties with examples.", "Differentiate between 2PL and timestamp ordering.", "Explain B+ tree indexing.", "What is a deadlock? Explain its prevention."],
    "Operating Systems": ["Explain process states with a diagram.", "Solve the given problem using Round Robin scheduling (quantum = 2).", "Explain the Banker's algorithm with an example.", "Compare paging and segmentation.", "Explain page replacement algorithms: FIFO, LRU, Optimal.", "What is thrashing?", "Explain semaphores and the producer-consumer problem."],
    "Engineering Mathematics": ["Find the eigenvalues and eigenvectors of the given matrix.", "Solve the differential equation dy/dx + y = e^x.", "Evaluate the double integral over the given region.", "Find the Fourier series of f(x) = x in (-pi, pi).", "Test the convergence of the given series.", "Find the Laplace transform of t sin at."],
    "Principles of Management": ["Explain Fayol's 14 principles of management.", "Discuss the steps in the planning process.", "Explain Maslow's need hierarchy theory.", "Differentiate between formal and informal organisation.", "What is span of control?", "Case study: analyse the leadership style of the manager."],
    "Business Economics": ["Explain the law of demand and its exceptions.", "Derive the equilibrium of a firm under perfect competition.", "Explain price elasticity of demand and its measurement.", "Discuss the causes of inflation.", "Explain the concept of opportunity cost.", "Differentiate between monopoly and monopolistic competition."],
    "Financial Accounting": ["Prepare a trial balance from the given ledger balances.", "Pass journal entries for the given transactions.", "Prepare the trading and profit and loss account.", "Explain the straight-line and WDV methods of depreciation.", "Prepare a bank reconciliation statement.", "Explain accounting concepts and conventions."],
    "Business Statistics": ["Calculate the mean and standard deviation of the given data.", "Find Karl Pearson's coefficient of correlation.", "Fit a regression line of Y on X.", "Explain types of sampling.", "Calculate the index number using Fisher's method.", "Explain the components of a time series."],
    "Communication Skills": ["Write a business email declining a vendor's proposal.", "Explain the barriers to effective communication.", "Prepare a cover letter for an internship.", "Write a report on the college tech fest.", "Explain the 7 Cs of communication.", "Prepare a 2-minute self-introduction for an interview."],
}


def esc(t):
    return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("latin-1", "replace").decode("latin-1")


def wrap(t, n=92):
    out, line = [], ""
    for w in t.split():
        if len(line) + len(w) + 1 > n:
            out.append(line)
            line = w
        else:
            line = f"{line} {w}".strip()
    return out + ([line] if line else [])


def make_pdf(school, title, meta, questions, answers=False):
    lines = [("F2", 15, school), ("F2", 13, title), ("F1", 10, meta), ("F1", 10, "-" * 100)]
    if not answers:
        lines.append(("F1", 10, "General instructions: All questions are compulsory. Marks are shown against each question."))
        lines.append(("F1", 10, ""))
    for i, q in enumerate(questions, 1):
        qq = q if q.isascii() else f"[Hindi] {q.encode('ascii', 'ignore').decode() or 'Answer in Hindi.'}"
        first = True
        for w in wrap(f"Q{i}. {qq}" + ("" if answers else f"   [{random.choice([2, 3, 4, 5])} marks]")):
            lines.append(("F1", 11, w if first else "      " + w))
            first = False
        if answers:
            for w in wrap("Answer: Key points expected — definition / formula, correct working with units, final answer and a labelled diagram where relevant. Award step marks for method."):
                lines.append(("F3", 10, "      " + w))
        lines.append(("F1", 6, ""))
    pages, cur, y = [], [], 800
    for f, s, t in lines:
        if y < 60:
            pages.append(cur)
            cur, y = [], 800
        cur.append((f, s, y, t))
        y -= s + 6
    pages.append(cur)
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", None,
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Oblique >>"]
    kids = []
    for n, pg in enumerate(pages, 1):
        body = "".join(f"BT /{f} {s} Tf 48 {y} Td ({esc(t)}) Tj ET\n" for f, s, y, t in pg)
        body += f"BT /F1 8 Tf 280 30 Td (Page {n} of {len(pages)}) Tj ET\n"
        objs.append(f"<< /Length {len(body.encode('latin-1'))} >>\nstream\n{body}endstream")
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R >> >> /Contents {len(objs)} 0 R >>")
        kids.append(len(objs))
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>"
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    x = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + "".join(f"{o:010d} 00000 n \n" for o in offs).encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF".encode()
    return out


async def store(tid, data, name):
    path = await put_object(tid, data, "pdf", "application/pdf")
    fid = new_id()
    await db.files.insert_one({"id": fid, "tenant_id": tid, "path": path, "content_type": "application/pdf", "ext": "pdf", "kind": "upload",
                               "is_deleted": False, "size": len(data), "name": name, "uploaded_by": "Seed", "created_at": now_iso()})
    return f"/api/files/{fid}"


async def seed_papers(tid, plan):
    if await db.question_papers.count_documents({"tenant_id": tid}):
        print(tid, "papers exist")
        return
    t = await db.tenants.find_one({"id": tid}, {"_id": 0, "name": 1})
    n = 0
    for gid, gname, subject, exams in plan:
        qs = BANK.get(subject, BANK["English"])
        for year, exam in exams:
            random.seed(f"{tid}{gid}{subject}{year}{exam}")
            pick = random.sample(qs, min(len(qs), random.randint(6, 9)))
            mm = 80 if exam in ("Annual", "Board", "End Semester") else 40 if exam in ("Half-Yearly", "Mid Semester", "Pre-Board") else 300 if "JEE" in exam else 100
            dur = 180 if mm >= 80 else 90
            meta = f"{gname}  |  Max. marks: {mm}  |  Time: {dur // 60} h {dur % 60:02d} min  |  Session {year}"
            title = f"{subject} — {exam} Examination {year}"
            url = await store(tid, make_pdf(t["name"], title, meta, pick), f"{subject} {exam} {year}.pdf")
            sol = ""
            if random.random() < 0.7:
                sol = await store(tid, make_pdf(t["name"], f"{title} — Answer key / marking scheme", meta, pick, answers=True), f"{subject} {exam} {year} solutions.pdf")
            await db.question_papers.insert_one({"id": new_id(), "tenant_id": tid, "group_id": gid, "group_name": gname, "subject": subject,
                                                 "year": year, "exam": exam, "title": title, "max_marks": mm, "duration_min": dur,
                                                 "file_url": url, "file_name": f"{subject} {exam} {year}.pdf", "solution_url": sol,
                                                 "uploaded_by": "Seed", "uploaded_by_name": "Exam cell", "is_deleted": False, "created_at": now_iso()})
            n += 1
    print(tid, "papers", n)


async def school_plan(tid, exams):
    grades = await db.grades.find({"tenant_id": tid}, {"_id": 0}).to_list(50)
    subs = await db.subjects.find({"tenant_id": tid}, {"_id": 0}).to_list(100)
    return [(g["id"], g["name"], s["name"], exams) for g in grades for s in subs if g["id"] in s.get("grade_ids", [])]


async def fill_attendance(tid):
    ay = await db.academic_years.find_one({"tenant_id": tid, "is_current": True}, {"_id": 0})
    if not ay:
        return
    studs = await db.students.find({"tenant_id": tid, "current.academic_year_id": ay["id"], "current.section_id": {"$exists": True}}, {"_id": 0, "id": 1, "current": 1}).to_list(5000)
    holidays = {"2026-08-15", "2026-10-02", "2026-10-20", "2026-11-09", "2026-11-10", "2026-11-24"}
    d, end, docs = date.fromisoformat(ay["start_date"]), date.today() - timedelta(days=1), []
    have = {(a["student_id"], a["date"]) for a in await db.attendance.find({"tenant_id": tid, "academic_year_id": ay["id"]}, {"_id": 0, "student_id": 1, "date": 1}).to_list(200000)}
    while d <= end:
        ds = d.isoformat()
        if d.weekday() != 6 and d.month != 5 and ds not in holidays and not ("2026-06-01" <= ds <= "2026-06-14"):
            for s in studs:
                if (s["id"], ds) in have:
                    continue
                random.seed(f"{s['id']}{ds}")
                bias = (hash(s["id"]) % 7) / 100
                x = random.random()
                st = "Absent" if x < 0.04 + bias else "Late" if x < 0.08 + bias else "Leave" if x < 0.10 + bias else "Half-Day" if x < 0.11 + bias else "Present"
                docs.append({"id": new_id(), "tenant_id": tid, "student_id": s["id"], "date": ds, "status": st, "section_id": s["current"]["section_id"],
                             "academic_year_id": ay["id"], "marked_by": "Seed", "marked_at": now_iso(), "note": "Medical leave" if st == "Leave" else ""})
        d += timedelta(days=1)
    if docs:
        await db.attendance.insert_many(docs)
    print(tid, "attendance added", len(docs))


async def fill_batch_attendance(tid):
    for b in await db.batches.find({"tenant_id": tid}, {"_id": 0}).to_list(100):
        studs = [s["id"] for s in await db.students.find({"tenant_id": tid, "batch_ids": b["id"]}, {"_id": 0, "id": 1}).to_list(500)]
        have = {a["date"] for a in await db.batch_attendance.find({"tenant_id": tid, "batch_id": b["id"]}, {"_id": 0, "date": 1}).to_list(5000)}
        days = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
        wd = {days[x] for x in b.get("days", [])}
        d, end, docs = date.fromisoformat(b.get("start_date", "2026-04-06")), date.today() - timedelta(days=1), []
        while d <= end:
            ds = d.isoformat()
            if d.weekday() in wd and ds not in have:
                random.seed(f"{b['id']}{ds}")
                docs.append({"id": new_id(), "tenant_id": tid, "batch_id": b["id"], "date": ds, "marked_by": "Seed", "created_at": now_iso(),
                             "records": {s: ("A" if random.random() < 0.07 else "L" if random.random() < 0.05 else "P") for s in studs}})
            d += timedelta(days=1)
        if docs:
            await db.batch_attendance.insert_many(docs)
        print(tid, b["name"], "batch days added", len(docs))


async def main():
    await init_storage()
    await seed_papers("t_greenfield", await school_plan("t_greenfield", [("2025-26", "Annual"), ("2025-26", "Half-Yearly"), ("2024-25", "Annual"), ("2023-24", "Annual")]))
    await seed_papers("t_chitkara", await school_plan("t_chitkara", [("2025-26", "End Semester"), ("2025-26", "Mid Semester"), ("2024-25", "End Semester"), ("2023-24", "End Semester")]))
    courses = await db.courses.find({"tenant_id": "t_apex"}, {"_id": 0}).to_list(20)
    ex = {"JEE": [("2025", "JEE Main"), ("2025", "JEE Advanced"), ("2024", "JEE Main"), ("2023", "JEE Main")],
          "NEET": [("2025", "NEET"), ("2024", "NEET"), ("2023", "NEET"), ("2025", "Mock Test")],
          "Foundation": [("2025", "Olympiad"), ("2024", "Olympiad"), ("2025", "Mock Test")]}
    plan = [(c["id"], c["name"], s, next(v for k, v in ex.items() if k in c["name"])) for c in courses for s in c.get("subjects", [])]
    await seed_papers("t_apex", plan)
    for t in ("t_greenfield", "t_chitkara"):
        await fill_attendance(t)
    await fill_batch_attendance("t_apex")


if __name__ == "__main__":
    asyncio.run(main())
