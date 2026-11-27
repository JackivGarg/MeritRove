# MERITrove Campus

MERITrove helps university students turn career preparation into practical work they can show. Choose a target role, build a weekly plan based on your current skills, and present work from a campus project in your Career Card.

## Demo

1. From the landing page, choose **Start your journey**. In **Career**, save **Backend intern** as the target role.
2. Select skills you already know, choose **Build roadmap**, and check off a week. **Readiness** shows the check-in.
3. In **Tasks**, start **Build a campus events API**. Use the sample project details or submit your own link and contribution.
4. Open the **Career Card** and choose **Print / save as PDF**.
5. In **Hiring**, preview the sample backend internship and save a demo application with your project attached.

Goals, check-ins, drafts, submissions, and sample applications are saved in the current browser. Hiring listings are fictional, and Community Circles are local selections.

## Development

Use Node.js 24 or later and npm. Run `npm ci` and `npm run dev -- --port 5174`. Run `npm test` for automated checks and `npm run build` for the production bundle.

With the development server running, `python tests/browser_smoke.py` checks the flow in Microsoft Edge. The smoke test uses Python Playwright.
