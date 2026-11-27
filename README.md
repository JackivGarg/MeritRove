# MERITrove

**Learn. Build. Show.**

MERITrove helps university students turn a career goal into a weekly plan, practical work, and evidence they can show in an interview or share with a reviewer.

## The problem on campus

A student can finish a Python course and still sit down after class with no clear answer to “What should I build this week?” The resources for learning, interview practice, finding collaborators, and showing work often sit in separate places. Students have to work out how to connect them on their own.

| What students face | How MERITrove responds | What the student gets |
| --- | --- | --- |
| **“I want a tech role. Where do I start?”** | The **Direction Planner** uses a target role, current skills, and available hours. It lays out weekly milestones, effort estimates, and a definition of done. | A first step they can start today and a place to pick up again next week. |
| **“I can follow a tutorial. Can I build it myself?”** | **Tasks** provides weekly and biweekly briefs for building, testing, or debugging. Relevant milestones link directly to a brief. | Practice making implementation decisions and a deliverable they can submit and explain. |
| **“I’m stuck. Who can help?”** | **Circles** helps students search for groups working toward similar goals. A task can open a relevant Circle search. | A way to find peers who can discuss a specific blocker while there is still time to use the feedback. |
| **“What should I practise before my interview?”** | **Readiness** brings preparation evidence into one view. **Interview Practice** gives students a place to practise and review feedback. GitHub and LeetCode reviews add project and coding-practice context. | A clearer decision about where to spend their next practice session and a chance to explain their work out loud. |
| **“My résumé says ‘built a model.’ How do I show what I did?”** | The **Career Card** lets students select and arrange recorded projects, milestones, and coding activity. Submitted projects can include a reflection and a pinned commit. | A reviewer can inspect the exact version the student shared and ask about a real decision, contribution, or test. |

## What makes MERITrove different

**The same piece of work can follow the student from a roadmap milestone to a task brief to a Career Card entry.** The roadmap gives them a reason to start. The task gives them a definition of done. The submission keeps the project, the student’s reflection, and the exact commit together. A reviewer can then ask a specific question about that project.

For example, “Built a model” is a broad claim. A reviewer who opens the submitted project can ask how the student chose a baseline, tested missing inputs, or handled a failed prediction. The student has something concrete to point to when answering.

## How a student uses it

Imagine a student who knows basic Python, wants an applied machine learning internship, and has six hours a week. Their goal feels broad, so they keep watching tutorials without a clear deliverable. Here’s how MERITrove gives them something they can act on.

1. **Choose one concrete next step.** The student enters their target role, current skills, and weekly availability. The roadmap breaks their goal into weekly milestones. One milestone asks them to serve a model behind a small API and document how it handles errors. The student can see what to deliver, how much effort to allow, and when to mark the milestone complete.
2. **Turn a broad skill into practical work.** The milestone links to an inference API task. The brief asks the student to define the input and output, test what happens when required input is missing, and submit a repository, pinned commit, and reflection. The student leaves with a specific piece of work and a record of the choices they made.
3. **Get help with a real blocker.** From the task, the student can search Circles for peers working on similar problems. They can ask a focused question about testing invalid requests and use any feedback before they finish.
4. **Use the project to prepare for an interview.** The student can practise explaining why they chose a particular validation rule or how they tested their API. Mock interview feedback and Readiness signals help them decide what to practise next.
5. **Choose what to share.** After completing the task, the student can feature the submission in their Career Card. A reviewer can read the reflection and inspect the exact commit the student selected. The student can also export a project preview to share directly.

Each step answers a decision students face between class and placements. They know what to start, what finished work looks like, where to ask for help, and how to talk about what they built.

## How the prototype works

For a task like building an inference API, MERITrove keeps three records with distinct meanings.

| Record | What it tells the student or reviewer |
| --- | --- |
| **Weekly check-in** | The student marks a roadmap milestone complete. They can return the following week and see where they left off. |
| **Task submission** | The student submits a repository, a pinned commit, and a reflection. The app checks that the submission includes the items required by the brief, such as a named file in the file list. A reviewer can open that commit to assess the implementation. |
| **Career Card entry** | The student selects the submission in the workshop and places it on their card. Someone reading it can follow the reflection back to the version of the API the student chose to share. |

The **Hiring** view gives students an example of how that evidence might be read. An illustrative internship lists the skills and project work a reviewer would look for. Students can compare their preparation with the example and export a preview of a project they would discuss in an interview.

The prototype uses **React and TypeScript** for the interface, **FastAPI** for application logic, and **PostgreSQL on Supabase** to save work across visits.
