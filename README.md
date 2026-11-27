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

## What we built during the buildathon

MERITrove began as an interview-practice tool and already had student preparation features before the event. The buildathon work connects those pieces into a clearer path from a student’s goal to evidence they can share.

- **Roadmap.** Simplified the intake around role, current skills, and weekly time. Added a focused next step and direct weekly check-ins.
- **Tasks and feedback.** Linked relevant briefs from the roadmap, preserved access to an active assignment when the student changes direction, and added a route from a task to a relevant Circle search.
- **Career Card.** Added a submission receipt and a direct way to feature completed work in the Career Card workshop.
- **Hiring.** Added example internship cards that show the offer alongside skills and evidence. Students can compare an example target with their Readiness score and export a preview of one submitted project.

## How the prototype works

The interface uses **React and TypeScript**. A **FastAPI** backend handles account access, roadmaps, tasks, community activity, and evidence. **PostgreSQL on Supabase** stores the application records. The roadmap, assignment, submission, and Career Card use those records to keep work available across visits.

Task submission checks the delivery contract, such as required artifacts and declared paths. A repository link and pinned commit let someone inspect what the student submitted. The student reports milestone completion, and reviewers assess the quality of the work. Hiring listings and thresholds are illustrative. Readiness represents preparation evidence, and the sample cards use it as one comparison point.
