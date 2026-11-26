export const roles = [
  {
    id: "backend",
    title: "Backend intern",
    description: "Build the APIs and data services that applications depend on.",
    skills: "HTTP, databases, and testing",
  },
  {
    id: "frontend",
    title: "Frontend intern",
    description: "Build interfaces that people can navigate and use on different devices.",
    skills: "HTML, CSS, JavaScript, and accessibility",
  },
  {
    id: "data",
    title: "Data analyst intern",
    description: "Turn raw data into findings people can use to make decisions.",
    skills: "SQL, data cleaning, and visualisation",
  },
] as const;

export type RoleId = (typeof roles)[number]["id"];
