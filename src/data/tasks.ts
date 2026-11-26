export const tasks = {
  "campus-events-api": {
    role: "Backend intern",
    title: "Build a campus events API",
    brief: "Students miss events when details are scattered across group chats. Build an API that lists upcoming events and filters them by category.",
    deliverables: [
      "An endpoint that returns event names, dates, categories, and venues.",
      "One example request and response in the project README.",
    ],
  },
  "campus-events-board": {
    role: "Frontend intern",
    title: "Build a campus events board",
    brief: "Give students one screen for finding upcoming campus events and filtering them by interest.",
    deliverables: [
      "A responsive list showing each event’s title, date, and venue.",
      "A category filter and a message when no events match.",
    ],
  },
  "campus-event-survey": {
    role: "Data analyst intern",
    title: "Analyse a campus event survey",
    brief: "Use fictional survey responses to find which types of events students want and when they can attend.",
    deliverables: [
      "A cleaned sample dataset and two summaries of the responses.",
      "A short recommendation that explains the limits of the sample.",
    ],
  },
} as const;

export type TaskId = keyof typeof tasks;

export const sampleTaskId: TaskId = "campus-events-api";
