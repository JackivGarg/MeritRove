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

## Walkthrough from the submission video

The **2:45 demo** uses the working prototype and a populated demo account. The student is working toward an applied machine learning role.

| Video time | What to look for |
| --- | --- |
| **0:23–0:58 · Roadmap** | Target role, current skills, and weekly availability shape the plan. The next milestone shows a small, specific action and how the student will know it is done. |
| **0:58–1:26 · Tasks and Circles** | A related inference API brief asks the student to build, handle invalid input, and test the result. The submission captures a repository and commit. The Circles search gives the student somewhere to ask how others would test missing inputs. |
| **1:26–2:08 · Evidence and interview practice** | The Career Card shows recorded work. The workshop lets students decide which achievements to feature. Interview practice gives them a way to rehearse explaining the decisions behind that work. |
| **2:08–2:45 · Hiring and buildathon recap** | Sample internships show offers, skills, example Readiness targets, and the kind of project evidence a reviewer would inspect. The closing explains what we connected during the event. |

## What we built during the buildathon

MERITrove began as an interview-practice tool and already had student preparation features before the event. The buildathon work connects those pieces into a clearer path from a student’s goal to evidence they can share.

- **Roadmap.** Simplified the intake around role, current skills, and weekly time. Added a focused next step and direct weekly check-ins.
- **Tasks and feedback.** Linked relevant briefs from the roadmap, preserved access to an active assignment when the student changes direction, and added a route from a task to a relevant Circle search.
- **Career Card.** Added a submission receipt and a direct way to feature completed work in the Career Card workshop.
- **Hiring.** Added example internship cards that show the offer alongside skills and evidence. Students can compare an example target with their Readiness score and export a preview of one submitted project.

## How the prototype works

The interface uses **React and TypeScript**. A **FastAPI** backend handles account access, roadmaps, tasks, community activity, and evidence. **PostgreSQL on Supabase** stores the application records. The roadmap, assignment, submission, and Career Card use those records to keep work available across visits.

Task submission checks the delivery contract, such as required artifacts and declared paths. A repository link and pinned commit let someone inspect what the student submitted. The student reports milestone completion, and reviewers assess the quality of the work. Hiring listings and thresholds are illustrative. Readiness represents preparation evidence, and the sample cards use it as one comparison point.
