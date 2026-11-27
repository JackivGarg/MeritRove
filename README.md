# MERITrove Campus

MERITrove helps university students turn career preparation into practical work they can show. Choose a target role, get a small campus project, and use the Career Card to present the work and explain your contribution.

## Demo

1. Save **Backend intern** as the target role.
2. Start **Build a campus events API**.
3. Use the sample project details or enter your own link and contribution. Submit the project.
4. Open the Career Card and choose **Print / save as PDF**.

Goals, tasks, and submissions are saved in the current browser.

## Development

Use Node.js 24 or later and npm. Run `npm ci` and `npm run dev -- --port 5174`. Run `npm test` for automated checks and `npm run build` for the production bundle.

With the development server running, `python tests/browser_smoke.py` checks the flow in Microsoft Edge. The smoke test uses Python Playwright.
